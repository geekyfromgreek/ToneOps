"""Offline tests for custom sentence input, auto-entity extraction, and SQLite persistence."""

from pathlib import Path

from fastapi.testclient import TestClient

from toneops.checkers import extract_entities_from_text
from toneops.config import Settings
from toneops.main import create_app
from toneops.pipeline import SynthesisResult, TranscriptionResult
from toneops.schemas import WordTimestamp


class _FakeVoiceClient:
    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
    ) -> SynthesisResult:
        _ = (text, language_code, model, speaker, dict_id)
        return SynthesisResult(audio_bytes=b"RIFFfakewavdata", latency_ms=210, duration_sec=2.1)

    def transcribe_dual(self, *, audio_path: Path, language_code: str) -> TranscriptionResult:
        _ = (audio_path, language_code)
        return TranscriptionResult(
            verbatim="आपका EMI एक सौ चौरासी रुपये है",
            codemix="Aapka EMI ₹184 hai",
            word_timestamps=[
                WordTimestamp(text="EMI", start_sec=0.2, end_sec=0.5),
            ],
        )

    def propose_repair(
        self,
        *,
        expected_text: str,
        heard_text: str,
        failed_reason: str,
    ) -> str:
        _ = (heard_text, failed_reason)
        return expected_text.replace("₹1,840", "Rs. 1840")


def test_extract_entities_from_text_detects_currency_dosage_and_codes() -> None:
    text = "आपका EMI ₹1,840 है, PNR 2418907563, dose 2.5 mg."
    entities = extract_entities_from_text(text)
    types = {e.field_type for e in entities}
    values = {e.expected_value for e in entities}
    assert {"currency", "booking_code", "dosage"}.issubset(types)
    assert "₹1840" in values
    assert "2418907563" in values
    assert "2.5 mg" in values


def test_custom_case_run_retest_and_sqlite_persistence(tmp_path: Path) -> None:
    audio_root = tmp_path / "audio"
    cfg = Settings(_env_file=None)
    fake = _FakeVoiceClient()

    app1 = create_app(settings=cfg, voice_client=fake, audio_root=audio_root)
    client1 = TestClient(app1)

    created = client1.post(
        "/v1/runs",
        json={
            "title": "Custom Hindi EMI test",
            "packs": [],
            "models": ["bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 10,
            "languages": ["hi-IN"],
            "customCases": [
                {
                    "text": "आपका EMI ₹1,840 है।",
                    "language": "hi-IN",
                    "pack": "banking",
                }
            ],
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]

    executed = client1.post(f"/v1/runs/{run_id}/execute")
    assert executed.status_code == 200
    body = executed.json()
    assert body["completedCases"] == 1
    case_id = body["items"][0]["caseId"]
    assert case_id == "CUSTOM-1"
    wav_name = body["items"][0]["audioUrl"].rsplit("/", 1)[-1]

    # Retest must work for custom cases too.
    retest = client1.post(f"/v1/runs/{run_id}/cases/{case_id}/retest")
    assert retest.status_code == 200
    assert retest.json()["fixAttempt"] is not None

    # Simulate process restart with wiped disk audio: SQLite must restore run & WAV bytes.
    (audio_root / run_id / wav_name).unlink()
    app2 = create_app(settings=cfg, voice_client=fake, audio_root=audio_root)
    client2 = TestClient(app2)

    persisted = client2.get(f"/v1/runs/{run_id}")
    assert persisted.status_code == 200
    assert persisted.json()["id"] == run_id

    audio_resp = client2.get(f"/v1/audio/{run_id}/{wav_name}")
    assert audio_resp.status_code == 200
    assert audio_resp.content == b"RIFFfakewavdata"


def test_speakers_registry_matches_installed_sdk() -> None:
    import typing

    from sarvamai.types.text_to_speech_speaker import TextToSpeechSpeaker

    from toneops.schemas import SPEAKERS_BY_MODEL

    sdk_speakers = set(typing.get_args(typing.get_args(TextToSpeechSpeaker)[0]))
    for model, speakers in SPEAKERS_BY_MODEL.items():
        assert len(speakers) > 0, f"No speakers configured for {model}"
        for speaker in speakers:
            assert speaker in sdk_speakers, f"{speaker} for {model} is not in sarvamai SDK"

    app = create_app(Settings(_env_file=None))
    client = TestClient(app)
    resp = client.get("/v1/speakers")
    assert resp.status_code == 200
    assert resp.json() == SPEAKERS_BY_MODEL
