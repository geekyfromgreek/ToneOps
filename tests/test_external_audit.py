"""Security and API tests for external webhook auditing, BYO audio, Langfuse stats, and CLI."""

from __future__ import annotations

import base64
import importlib.util
import io
import wave
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.external_audit import (
    MAX_AUDIO_BYTES,
    ExternalAuditSecurityError,
    fetch_audio_from_webhook,
    validate_audio_bytes,
    validate_public_https_url,
)
from toneops.main import create_app
from toneops.pipeline import SynthesisResult, TranscriptionResult

_CLI_PATH = Path(__file__).resolve().parent.parent / "scripts" / "toneops_cli.py"
_SPEC = importlib.util.spec_from_file_location("toneops_cli", _CLI_PATH)
assert _SPEC and _SPEC.loader
toneops_cli = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(toneops_cli)


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://example.com/tts",
        "file:///etc/passwd",
        "https://localhost/tts",
        "https://127.0.0.1/tts",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/tts",
        "https://192.168.1.10/tts",
        "https://[::1]/tts",
    ],
)
def test_validate_public_https_url_blocks_ssrf_targets(bad_url: str) -> None:
    with pytest.raises(ExternalAuditSecurityError):
        validate_public_https_url(bad_url)


def test_validate_public_https_url_blocks_private_dns_resolution() -> None:
    def _fake_resolver(*_args: object, **_kwargs: object) -> list[tuple[object, ...]]:
        return [(2, 1, 6, "", ("10.20.30.40", 443))]

    with pytest.raises(ExternalAuditSecurityError, match="non-public"):
        validate_public_https_url("https://agent.example.com/speak", resolver=_fake_resolver)


def test_validate_audio_bytes_checks_magic_and_size() -> None:
    wav = _make_wav_bytes()
    assert validate_audio_bytes(wav) == ".wav"

    with pytest.raises(ExternalAuditSecurityError, match="Unsupported"):
        validate_audio_bytes(b"not-an-audio-file-at-all")

    with pytest.raises(ExternalAuditSecurityError, match="10 MB"):
        validate_audio_bytes(b"x" * (MAX_AUDIO_BYTES + 1))


def test_fetch_audio_from_webhook_accepts_json_base64_and_rejects_redirect() -> None:
    wav = _make_wav_bytes()
    b64 = base64.b64encode(wav).decode("ascii")

    def _public_dns(*_args: object, **_kwargs: object) -> list[tuple[object, ...]]:
        return [(2, 1, 6, "", ("93.184.216.34", 443))]

    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"audioBase64": b64})
    )
    with httpx.Client(transport=ok_transport, follow_redirects=False) as client:
        out, ext = fetch_audio_from_webhook(
            url="https://agent.example.com/tts",
            text="Hello",
            language="en-IN",
            resolver=_public_dns,
            http_client=client,
        )
        assert ext == ".wav"
        assert out == wav

    redir_transport = httpx.MockTransport(
        lambda _req: httpx.Response(302, headers={"Location": "https://169.254.169.254"})
    )
    with (
        httpx.Client(transport=redir_transport, follow_redirects=False) as client,
        pytest.raises(ExternalAuditSecurityError, match="redirects"),
    ):
        fetch_audio_from_webhook(
            url="https://agent.example.com/tts",
            text="Hello",
            language="en-IN",
            resolver=_public_dns,
            http_client=client,
        )


class _FakeSttClient:
    def synthesize(self, **_kwargs: object) -> SynthesisResult:
        return SynthesisResult(audio_bytes=_make_wav_bytes(), latency_ms=100, duration_sec=0.5)

    def transcribe_dual(self, *, audio_path: Path, language_code: str, keyterms=None) -> TranscriptionResult:
        _ = (audio_path, language_code, keyterms)
        return TranscriptionResult(
            verbatim="Your appointment is scheduled for three by eleven.",
            codemix="Your appointment is scheduled for three by eleven.",
            word_timestamps=None,
        )

    def propose_repair(self, *, expected_text: str, heard_text: str, failed_reason: str) -> str:
        _ = (heard_text, failed_reason)
        return expected_text


def test_audit_audio_and_tracing_stats_endpoints(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeSttClient(), audio_root=tmp_path / "a"))

    resp = client.post(
        "/v1/audit-audio",
        files={"file": ("ext.wav", _make_wav_bytes(), "audio/wav")},
        data={
            "expectedText": "Your appointment is scheduled for 3/11.",
            "language": "en-IN",
            "pack": "banking",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["prama5l"]["verdict"] == "block"
    assert body["prama5l"]["primaryAttribution"] == "template_ambiguity"

    # Webhook rejects internal SSRF target cleanly with HTTP 400
    bad = client.post(
        "/v1/audit-webhook",
        json={
            "url": "https://127.0.0.1/speak",
            "expectedText": "Hello",
            "language": "en-IN",
        },
    )
    assert bad.status_code == 400

    # Tracing stats endpoint wired
    tstats = client.get("/v1/tracing/stats")
    assert tstats.status_code == 200
    assert tstats.json()["backend"] in ("noop", "langfuse")


def test_toneops_cli_exit_codes() -> None:
    assert (
        toneops_cli.main(
            [
                "audit",
                "--expect",
                "Your appointment is scheduled for 3/11.",
                "--heard",
                "Your appointment is scheduled for three by eleven.",
                "--json",
            ]
        )
        == 1
    )
    assert (
        toneops_cli.main(
            [
                "audit",
                "--expect",
                "Hello welcome to ToneOps.",
                "--heard",
                "Hello welcome to ToneOps.",
            ]
        )
        == 0
    )
