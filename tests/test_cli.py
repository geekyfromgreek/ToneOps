"""Tests for the production-grade ToneOps CLI (`toneops.cli`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from toneops import cli


class _StubResponse:
    def __init__(self, status_code: int, payload: Any) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> Any:
        return self._payload


def _install_mock_http(
    monkeypatch: pytest.MonkeyPatch,
    routes: dict[tuple[str, str], _StubResponse],
) -> list[tuple[str, str, dict[str, Any]]]:
    calls: list[tuple[str, str, dict[str, Any]]] = []

    def _fake_request(
        method: str,
        url: str,
        *,
        timeout: float = 20.0,
        **kwargs: Any,
    ) -> tuple[dict[str, Any] | list[Any] | None, str | None]:
        calls.append((method, url, kwargs))
        # Match by path suffix
        for (m, path), stub in routes.items():
            if m == method and url.endswith(path):
                if stub.status_code >= 400:
                    return None, f"HTTP {stub.status_code} from {url}: {stub.text}"
                return stub.json(), None
        return None, f"HTTP 404 from {url}: not mocked"

    monkeypatch.setattr(cli, "_http_request", _fake_request)
    return calls


def test_cli_lint_local_fail_and_pass(capsys: pytest.CaptureFixture[str]) -> None:
    rc_fail = cli.main(["lint", "EMI on 3/11 <hapyp>", "--json", "--no-color"])
    out_fail = json.loads(capsys.readouterr().out)
    assert rc_fail == 1
    assert out_fail["status"] == "fail"
    assert out_fail["findings"]
    assert "3 November" in out_fail["suggestedRewrite"]

    rc_pass = cli.main(["lint", "Your OTP is 4 8 2 9.", "--json", "--no-color"])
    out_pass = json.loads(capsys.readouterr().out)
    assert rc_pass == 0
    assert out_pass["status"] == "pass"


def test_cli_lint_remote(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install_mock_http(
        monkeypatch,
        {
            ("POST", "/v1/eval/lint"): _StubResponse(
                200,
                {
                    "status": "fail",
                    "score": 35.0,
                    "findings": ["Misspelled tag <hapyp>"],
                    "attribution": "markup_leak",
                    "cleanedSuggestion": "EMI due on 3 November",
                },
            )
        },
    )
    rc = cli.main(["lint", "EMI <hapyp>", "--remote", "--api-url", "https://api.test", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert out["attribution"] == "markup_leak"
    assert calls[0][1] == "https://api.test/v1/eval/lint"


def test_cli_audit_offline_and_min_trust(capsys: pytest.CaptureFixture[str]) -> None:
    rc_ok = cli.main(
        [
            "audit",
            "--expect",
            "Your EMI is ₹1,840",
            "--heard",
            "Your EMI is 1840",
            "--min-trust",
            "80",
            "--json",
        ]
    )
    out_ok = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert out_ok["trustScore"] >= 80

    rc_block = cli.main(
        [
            "audit",
            "--expect",
            "Due on 3/11",
            "--heard",
            "Due on three by eleven",
            "--json",
        ]
    )
    out_block = json.loads(capsys.readouterr().out)
    assert rc_block == 1
    assert out_block["verdict"] == "block"


def test_cli_audit_file_and_webhook_conflict(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli.main(
        [
            "audit",
            "--expect",
            "Hello",
            "--file",
            "a.wav",
            "--webhook",
            "https://example.com/tts",
        ]
    )
    assert rc == 2
    assert "not both" in capsys.readouterr().err


def test_cli_audit_webhook_env_token_not_leaked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    secret_val = "sk-test-never-print-me"
    monkeypatch.setenv("MY_HOOK_TOKEN", secret_val)
    calls = _install_mock_http(
        monkeypatch,
        {
            ("POST", "/v1/audit-webhook"): _StubResponse(
                200,
                {
                    "id": "hook-1234",
                    "verbatimTranscript": "Your EMI is 1840",
                    "codemixTranscript": "Your EMI is ₹1,840",
                    "prama5l": {
                        "verdict": "ship",
                        "trustScore": 96.0,
                        "primaryAttribution": "clean",
                        "layers": [],
                    },
                },
            )
        },
    )
    rc = cli.main(
        [
            "audit",
            "--expect",
            "Your EMI is ₹1,840",
            "--webhook",
            "https://voice.example/synth",
            "--auth-env",
            "MY_HOOK_TOKEN",
            "--api-url",
            "https://api.test",
            "--no-color",
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert secret_val not in captured.out
    assert secret_val not in captured.err
    assert calls[0][2]["json"]["authToken"] == secret_val


def test_cli_audit_remote_multilayer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_mock_http(
        monkeypatch,
        {
            ("POST", "/v1/eval/multilayer"): _StubResponse(
                200,
                {
                    "verdict": "review",
                    "trustScore": 74.0,
                    "primaryAttribution": "stt_slip",
                    "layers": [
                        {"layer": 1, "status": "pass", "score": 100.0, "name": "Script"},
                    ],
                },
            )
        },
    )
    rc = cli.main(
        [
            "audit",
            "--expect",
            "IFSC SBIN0001234",
            "--heard",
            "SBIN0001234",
            "--remote",
            "--min-trust",
            "80",
            "--api-url",
            "https://api.test",
            "--no-color",
        ]
    )
    assert rc == 1
    assert "stt_slip" in capsys.readouterr().out


def test_cli_gate_pass_block_and_allow(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bench = tmp_path / "bench.json"
    bench.write_text(
        json.dumps(
            {
                "items": [
                    {
                        "caseId": "GOOD-1",
                        "language": "en-IN",
                        "pack": "banking",
                        "inputText": "Your OTP is 4 8 2 9.",
                        "verbatimTranscript": "Your OTP is 4 8 2 9",
                        "codemixTranscript": "Your OTP is 4829",
                    },
                    {
                        "caseId": "BAD-1",
                        "language": "en-IN",
                        "pack": "banking",
                        "inputText": "Due on 3/11",
                        "verbatimTranscript": "Due on three by eleven",
                        "codemixTranscript": "Due on 3/11",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    rc_fail = cli.main(["gate", str(bench), "--json"])
    out_fail = json.loads(capsys.readouterr().out)
    assert rc_fail == 1
    assert not out_fail["passed"]
    assert len(out_fail["violations"]) == 1

    rc_allow = cli.main(["gate", str(bench), "--allow-ids", "BAD-1", "--json"])
    out_allow = json.loads(capsys.readouterr().out)
    assert rc_allow == 0
    assert out_allow["passed"]

    rc_missing = cli.main(["gate", str(tmp_path / "missing.json")])
    assert rc_missing == 2
    capsys.readouterr()


def test_cli_status_healthy_and_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_mock_http(
        monkeypatch,
        {
            ("GET", "/health"): _StubResponse(
                200,
                {
                    "status": "ok",
                    "env": "production",
                    "sarvamKeyConfigured": True,
                    "betaVoiceConfigured": True,
                    "sessionCreditCap": 320.0,
                    "sessionCreditsUsed": 12.5,
                    "hackathonDay": 4,
                },
            ),
            ("GET", "/v1/cache/stats"): _StubResponse(
                200,
                {"backend": "redis", "hits": 14, "misses": 6, "entries": 6},
            ),
            ("GET", "/v1/tracing/stats"): _StubResponse(
                200,
                {"backend": "langfuse", "eventsRecorded": 22},
            ),
        },
    )
    rc = cli.main(["status", "--api-url", "https://api.test", "--no-color"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "REDIS" in out
    assert "LANGFUSE" in out
    assert "12.50 / 320.00" in out


def test_cli_status_network_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_mock_http(monkeypatch, {})
    rc = cli.main(["status", "--api-url", "https://down.test", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["healthy"] is False


def test_cli_scorecard_runs_methodology(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install_mock_http(
        monkeypatch,
        {
            ("GET", "/v1/scorecard"): _StubResponse(
                200,
                {
                    "creditsUsed": 8.4,
                    "creditBudget": 1000.0,
                    "humanLabelledClips": 6,
                    "judgePrecision": 0.91,
                    "judgeRecall": 0.85,
                    "fixRecoveryRate": 0.75,
                    "worseAfterFixCount": 0,
                    "modelRows": [
                        {
                            "model": "bulbul:v4-flash",
                            "casesRun": 12,
                            "entityPassRate": 0.833,
                            "meanWer": 0.042,
                            "p50TtfaMs": 420,
                            "p95TtfaMs": 890,
                            "creditsPerCase": 0.35,
                        }
                    ],
                },
            ),
            ("GET", "/v1/runs"): _StubResponse(
                200,
                [
                    {
                        "id": "run-abc12345",
                        "title": "Banking sweep",
                        "status": "completed",
                        "passCount": 8,
                        "failedCount": 1,
                        "reviewCount": 1,
                        "creditsUsed": 1.25,
                    }
                ],
            ),
        },
    )

    rc_sc = cli.main(["scorecard", "--api-url", "https://api.test", "--no-color"])
    out_sc = capsys.readouterr().out
    assert rc_sc == 0
    assert "bulbul:v4-flash" in out_sc

    rc_runs = cli.main(["runs", "--api-url", "https://api.test", "--limit", "5", "--no-color"])
    out_runs = capsys.readouterr().out
    assert rc_runs == 0
    assert "run-abc12345" in out_runs
    assert "8/ 1/1" in out_runs
    assert "Banking sweep" in out_runs

    rc_meth = cli.main(["methodology", "--offline", "--json"])
    out_meth = json.loads(capsys.readouterr().out)
    assert rc_meth == 0
    assert out_meth["shortName"] == "PRAMA-5L"
    assert len(out_meth["layers"]) == 5


def test_cli_doctor_offline_hides_secrets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    secret_key = "fake-secret-value-123"
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", secret_key)
    rc = cli.main(["doctor", "--offline", "--no-color"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "configured" in out
    assert secret_key not in out


def test_cli_http_request_handles_connect_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx.Client, "request", _boom)
    body, err = cli._http_request("GET", "https://unreachable.invalid/health", timeout=1.0)
    assert body is None
    assert err is not None and "ConnectError" in err
