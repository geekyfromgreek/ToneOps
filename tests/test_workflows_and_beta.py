"""Offline tests for opaque beta-voice alias, multi-model A/B Arena, and combo workflows."""

from pathlib import Path

from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.main import create_app
from toneops.pipeline import SynthesisResult, TranscriptionResult
from toneops.schemas import WordTimestamp


class _FakeMultiModelClient:
    def __init__(self) -> None:
        self.models_seen: list[str] = []

    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
    ) -> SynthesisResult:
        _ = (text, language_code, speaker, dict_id)
        self.models_seen.append(model)
        return SynthesisResult(audio_bytes=b"RIFFmulti", latency_ms=150, duration_sec=1.5)

    def transcribe_dual(self, *, audio_path: Path, language_code: str) -> TranscriptionResult:
        _ = (audio_path, language_code)
        return TranscriptionResult(
            verbatim="आपका EMI ₹1,840 है।",
            codemix="आपका EMI ₹1840 है।",
            word_timestamps=[WordTimestamp(text="EMI", start_sec=0.1, end_sec=0.4)],
        )

    def propose_repair(
        self,
        *,
        expected_text: str,
        heard_text: str,
        failed_reason: str,
    ) -> str:
        _ = (heard_text, failed_reason)
        return expected_text


def test_beta_voice_returns_503_when_unconfigured(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeMultiModelClient(), audio_root=tmp_path / "a"))

    health = client.get("/health").json()
    assert health["betaVoiceConfigured"] is False

    resp = client.post(
        "/v1/runs",
        json={
            "title": "Beta check",
            "packs": [],
            "models": ["beta-voice"],
            "speaker": "aparna_en_companion",
            "creditCap": 5,
            "customCases": [{"text": "Hello Rs. 500", "language": "en-IN", "pack": "banking"}],
        },
    )
    assert resp.status_code == 503


def test_beta_voice_alias_never_leaks_and_ab_arena_runs_both_models(tmp_path: Path) -> None:
    secret_id = "internal-test-alias-xyz"
    cfg = Settings(_env_file=None, TONEOPS_BETA_TTS_MODEL=secret_id)
    assert cfg.resolve_tts_model("beta-voice") == secret_id

    fake = _FakeMultiModelClient()
    client = TestClient(create_app(cfg, voice_client=fake, audio_root=tmp_path / "a"))

    health_resp = client.get("/health")
    assert health_resp.json()["betaVoiceConfigured"] is True
    assert secret_id not in health_resp.text

    created = client.post(
        "/v1/runs",
        json={
            "title": "A/B Beta vs Flash",
            "packs": [],
            "models": ["beta-voice", "bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 10,
            "customCases": [{"text": "आपका EMI ₹1,840 है।", "language": "hi-IN", "pack": "banking"}],
        },
    )
    assert created.status_code == 201
    assert created.json()["totalCases"] == 2
    run_id = created.json()["id"]

    executed = client.post(f"/v1/runs/{run_id}/execute")
    assert executed.status_code == 200
    assert secret_id not in executed.text
    items = executed.json()["items"]
    assert len(items) == 2
    assert {i["model"] for i in items} == {"beta-voice", "bulbul:v4-flash"}
    assert items[0]["audioUrl"] != items[1]["audioUrl"]


def test_doc_to_tests_workflow_extracts_entities(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeMultiModelClient(), audio_root=tmp_path / "a"))
    resp = client.post(
        "/v1/workflows/doc-to-tests",
        json={
            "text": "Invoice #482190 total is ₹2,450.\nTake 2.5 mg tablet twice daily.",
            "language": "en-IN",
            "pack": "banking",
        },
    )
    assert resp.status_code == 200
    candidates = resp.json()["candidates"]
    assert len(candidates) == 2
    assert any(e["fieldType"] == "currency" for e in candidates[0]["entities"])
    assert any(e["fieldType"] == "dosage" for e in candidates[1]["entities"])


def test_semantic_judge_clears_false_positive_review(tmp_path: Path) -> None:
    class _JudgePassClient(_FakeMultiModelClient):
        def transcribe_dual(self, *, audio_path: Path, language_code: str) -> TranscriptionResult:
            _ = (audio_path, language_code)
            return TranscriptionResult(
                verbatim="Give zero point zero five milligram drops",
                codemix="Give zero point zero five milligram drops",
                word_timestamps=[WordTimestamp(text="Give", start_sec=0.1, end_sec=0.3)],
            )

        def judge_semantic(
            self,
            *,
            expected_text: str,
            verbatim_transcript: str,
            codemix_transcript: str,
            failed_reasons: list[str],
        ) -> dict[str, str]:
            _ = (expected_text, verbatim_transcript, codemix_transcript, failed_reasons)
            return {"verdict": "pass", "reason": "Spoken milligram phrase matches 0.05 mg."}

    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_JudgePassClient(), audio_root=tmp_path / "a"))
    created = client.post(
        "/v1/runs",
        json={
            "title": "Semantic judge test",
            "packs": [],
            "models": ["bulbul:v4-flash"],
            "speaker": "aparna_en_companion",
            "creditCap": 5,
            "customCases": [{"text": "Give 0.05 mg drops", "language": "en-IN", "pack": "health"}],
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    executed = client.post(f"/v1/runs/{run_id}/execute")
    assert executed.status_code == 200
    item = executed.json()["items"][0]
    assert item["status"] == "pass"
    assert item["entityF1"] == 1.0
    assert item["failedFields"] == []


def test_doc_file_upload_and_platform_stack_endpoints(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeMultiModelClient(), audio_root=tmp_path / "a"))

    upload = client.post(
        "/v1/workflows/doc-file-to-tests",
        files={"file": ("invoice.txt", b"Invoice #901234 total Rs. 1,840 due today.", "text/plain")},
        data={"language": "en-IN", "pack": "banking"},
    )
    assert upload.status_code == 200
    assert upload.json()["filename"] == "invoice.txt"
    assert upload.json()["count"] >= 1

    for path in (
        "/v1/platform/token-telemetry",
        "/v1/platform/traces",
        "/v1/platform/assets",
        "/v1/platform/triage-queue",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code}"


def test_dynamic_scorecard_computes_model_rows_and_judge_metrics(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeMultiModelClient(), audio_root=tmp_path / "a"))

    created = client.post(
        "/v1/runs",
        json={
            "title": "Scorecard test",
            "packs": [],
            "models": ["bulbul:v4-flash", "bulbul:v3"],
            "speaker": "aparna_en_companion",
            "creditCap": 5,
            "customCases": [{"text": "Due on 3/11 for Rs. 1,840", "language": "en-IN", "pack": "banking"}],
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    executed = client.post(f"/v1/runs/{run_id}/execute")
    assert executed.status_code == 200
    item_id = executed.json()["items"][0]["id"]

    review = client.post(f"/v1/runs/{run_id}/cases/{item_id}/review", json={"label": "confirmed_bug"})
    assert review.status_code == 200

    sc = client.get("/v1/scorecard")
    assert sc.status_code == 200
    body = sc.json()
    assert body["isSampleData"] is False
    assert body["humanLabelledClips"] == 1
    assert len(body["modelRows"]) == 2
    assert "model" in body["modelRows"][0]
    assert isinstance(body["honestFailureNote"], str) and len(body["honestFailureNote"]) > 0


def test_retest_adhoc_and_deterministic_rewrite_fallback(tmp_path: Path) -> None:
    from toneops.pipeline import deterministic_rewrite_fallback, enforce_indian_date_order

    assert (
        enforce_indian_date_order(
            "Your appointment is on 3/11 at 10 AM.",
            "Your appointment is on March 11 at 10 AM.",
        )
        == "Your appointment is on 3 November at 10 AM."
    )
    assert (
        enforce_indian_date_order(
            "Due on 5/12.",
            "Due on 5 December.",
        )
        == "Due on 5 December."
    )

    cleaned = deterministic_rewrite_fallback("<hapyp>Due on 3/11 for ₹1,840 [LAUGHH]")
    assert "<hapyp>" not in cleaned
    assert "[LAUGHH]" not in cleaned
    assert "3 November" in cleaned
    assert "Rs. 1840" in cleaned

    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=_FakeMultiModelClient(), audio_root=tmp_path / "a"))
    resp = client.post(
        "/v1/retest-adhoc",
        json={
            "caseId": "ADV-DATE-SLASH-EN",
            "pack": "banking",
            "language": "en-IN",
            "model": "bulbul:v4-flash",
            "speaker": "aparna_en_companion",
            "inputText": "Your payment is due on 3/11.",
            "verbatimTranscript": "Your payment is due on three by eleven.",
            "codemixTranscript": "Your payment is due on 3/11.",
            "wer": 0.35,
            "beforeAudioUrl": "/sample-audio/ADV-DATE-SLASH-EN.wav",
            "failedReason": "Slash date spoken as fraction.",
        },
    )
    assert resp.status_code == 200
    fix = resp.json()
    assert fix["afterAudioUrl"].startswith("/v1/audio/fix-")
    assert "outcome" in fix
    assert "afterText" in fix
    assert "beforeText" in fix
