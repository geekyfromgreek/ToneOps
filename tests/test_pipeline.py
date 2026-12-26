"""Offline tests for 11-language packs, live pipeline, audio route, and repair loop."""

from pathlib import Path

from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.main import create_app
from toneops.pipeline import SynthesisResult, TranscriptionResult, deterministic_rewrite_fallback
from toneops.schemas import WordTimestamp


class FakeSarvamClient:
    """Deterministic fake client returning a dropped-zero failure first, then fixed."""

    def __init__(self) -> None:
        self.synth_calls = 0

    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
    ) -> SynthesisResult:
        self.synth_calls += 1
        # Minimal valid-length WAV stub bytes
        return SynthesisResult(audio_bytes=b"RIFF" + b"\x00" * 4000, latency_ms=210, duration_sec=2.0)

    def transcribe_dual(self, *, audio_path: Path, language_code: str) -> TranscriptionResult:
        if audio_path.name.endswith("-after.wav"):
            return TranscriptionResult(
                verbatim="आपका ई एम आई एक हज़ार आठ सौ चालीस रुपये है कृपया पाँच तारीख तक जमा करें।",
                codemix="आपका EMI ₹1840 है, कृपया 5 तारीख तक जमा करें।",
                word_timestamps=[WordTimestamp(text="₹1840", start_sec=0.8, end_sec=1.5)],
            )
        return TranscriptionResult(
            verbatim="आपका ई एम आई एक सौ चौरासी रुपये है कृपया पाँच तारीख तक जमा करें।",
            codemix="आपका EMI ₹184 है, कृपया 5 तारीख तक जमा करें।",
            word_timestamps=[WordTimestamp(text="₹184", start_sec=0.8, end_sec=1.4)],
        )

    def propose_repair(self, *, expected_text: str, heard_text: str, failed_reason: str) -> str:
        return "आपका EMI एक हज़ार आठ सौ चालीस रुपये है, कृपया 5 तारीख तक जमा करें।"


def test_packs_endpoint_lists_all_11_languages(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None, TONEOPS_SESSION_CREDIT_CAP=80.0)
    client = TestClient(create_app(cfg, voice_client=FakeSarvamClient(), audio_root=tmp_path))
    resp = client.get("/v1/packs")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["languages"]) == 11
    assert body["totalCases"] >= 11


def test_full_run_execute_audio_review_and_retest(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None, TONEOPS_SESSION_CREDIT_CAP=80.0)
    fake = FakeSarvamClient()
    client = TestClient(create_app(cfg, voice_client=fake, audio_root=tmp_path))

    created = client.post(
        "/v1/runs",
        json={
            "title": "Banking HI smoke",
            "packs": ["banking"],
            "languages": ["hi-IN"],
            "models": ["bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 10.0,
            "maxCases": 1,
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]

    executed = client.post(f"/v1/runs/{run_id}/execute")
    assert executed.status_code == 200
    run = executed.json()
    assert run["status"] == "completed"
    assert run["failedCount"] == 1
    assert len(run["items"]) == 1
    item = run["items"][0]
    assert item["status"] == "fail"
    assert item["hasRealTimestamps"] is True

    # Audio route serves the synthesized WAV
    audio_resp = client.get(item["audioUrl"])
    assert audio_resp.status_code == 200
    assert audio_resp.headers["content-type"] == "audio/wav"

    # Human review
    rev = client.post(
        f"/v1/runs/{run_id}/cases/{item['id']}/review",
        json={"label": "confirmed_bug"},
    )
    assert rev.status_code == 200
    assert rev.json()["humanLabel"] == "confirmed_bug"

    # One-retry repair loop
    retest = client.post(f"/v1/runs/{run_id}/cases/{item['id']}/retest")
    assert retest.status_code == 200
    fix = retest.json()["fixAttempt"]
    assert fix is not None
    assert fix["outcome"] == "fixed"
    assert fake.synth_calls == 2

    # Exportable bug report
    exp = client.get(f"/v1/runs/{run_id}/export")
    assert exp.status_code == 200
    exp_body = exp.json()
    assert exp_body["failedCount"] == 1
    assert "BANK-HI-01" in exp_body["markdown"]
    assert "fixed" in exp_body["markdown"]

    # Scorecard reflects real evaluated case
    score = client.get("/v1/scorecard").json()
    assert score["isSampleData"] is False
    assert score["humanLabelledClips"] == 1
    assert score["fixRecoveryRate"] == 1.0


def test_deterministic_rewrite_fallback_expands_currency_and_codes() -> None:
    rewritten = deterministic_rewrite_fallback("आपका EMI ₹1,840 और PNR 4821950317 है।")
    assert "₹" not in rewritten
    assert "1840" in rewritten
    assert "4 8 2 1 9 5 0 3 1 7" in rewritten


def test_audio_route_blocks_path_traversal(tmp_path: Path) -> None:
    cfg = Settings(_env_file=None)
    client = TestClient(create_app(cfg, voice_client=FakeSarvamClient(), audio_root=tmp_path))
    resp = client.get("/v1/audio/..%2F..%2Fetc/passwd")
    assert resp.status_code == 404
