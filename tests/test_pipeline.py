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


def test_deterministic_rewrite_expands_shorthand_and_preserves_24_7() -> None:
    out = deterministic_rewrite_fallback(
        "<exctied>Loan ₹2.5Cr, fee ₹1.5L, charge ₹45k. Helpline 24/7. Due 3/11."
    )
    assert "Rs. 2.5 crore" in out
    assert "Rs. 1.5 lakh" in out
    assert "Rs. 45 thousand" in out
    assert "24 by 7" in out
    assert "24 July" not in out
    assert "3 November" in out
    assert "<exctied>" not in out


def test_split_wav_chunks_splits_long_pcm_and_preserves_short(tmp_path: Path) -> None:
    import wave

    from toneops.pipeline import split_wav_chunks

    sample_rate = 8000
    short_wav = tmp_path / "short.wav"
    with wave.open(str(short_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(b"\x00\x00" * (sample_rate * 10))
    chunks_short, temps_short = split_wav_chunks(short_wav, max_chunk_sec=25.0)
    assert len(chunks_short) == 1
    assert chunks_short[0] == (short_wav, 0.0)
    assert temps_short == []

    long_wav = tmp_path / "long.wav"
    with wave.open(str(long_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(b"\x00\x00" * (sample_rate * 52))
    chunks_long, temps_long = split_wav_chunks(long_wav, max_chunk_sec=25.0)
    try:
        assert len(chunks_long) == 3
        assert chunks_long[0][1] == 0.0
        assert chunks_long[1][1] == 25.0
        assert chunks_long[2][1] == 50.0
        assert len(temps_long) == 3
    finally:
        for t in temps_long:
            t.unlink(missing_ok=True)


def test_split_wav_chunks_snaps_to_silence_boundary(tmp_path: Path) -> None:
    import struct
    import wave

    from toneops.pipeline import split_wav_chunks

    sample_rate = 8000
    wav_path = tmp_path / "speech_with_pause.wav"
    # 30s of loud tone except a 0.3s pure-silence pause at [22.2s, 22.5s].
    samples = []
    for i in range(sample_rate * 30):
        t = i / float(sample_rate)
        samples.append(0 if 22.2 <= t <= 22.5 else 6000)
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))

    chunks, temps = split_wav_chunks(wav_path, max_chunk_sec=25.0)
    try:
        assert len(chunks) == 2
        assert chunks[0][1] == 0.0
        assert 22.1 <= chunks[1][1] <= 22.6
    finally:
        for t in temps:
            t.unlink(missing_ok=True)


def test_live_transcribe_dual_stitches_chunks_with_timestamp_offsets(tmp_path: Path) -> None:
    import wave
    from types import SimpleNamespace

    from toneops.pipeline import LiveSarvamVoiceClient

    sample_rate = 8000
    long_wav = tmp_path / "long_stitch.wav"
    with wave.open(str(long_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(b"\x00\x00" * (sample_rate * 30))

    class FakeSTT:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def transcribe(self, **kwargs):
            mode = kwargs["mode"]
            self.calls.append(mode)
            chunk_idx = sum(1 for m in self.calls if m == mode)
            if mode == "verbatim":
                return SimpleNamespace(
                    transcript=f"verb{chunk_idx}",
                    words=[SimpleNamespace(text=f"w{chunk_idx}", start=0.5, end=1.0)],
                )
            return SimpleNamespace(transcript=f"mix{chunk_idx}", words=None)

    client = LiveSarvamVoiceClient.__new__(LiveSarvamVoiceClient)
    client._client = SimpleNamespace(speech_to_text=FakeSTT())
    client._stt_model = "saaras:v4"
    result = client.transcribe_dual(audio_path=long_wav, language_code="en-IN")
    assert result.verbatim == "verb1 verb2"
    assert result.codemix == "mix1 mix2"
    assert result.word_timestamps is not None
    assert len(result.word_timestamps) == 2
    assert result.word_timestamps[0].start_sec == 0.5
    assert result.word_timestamps[1].start_sec == 25.5


def test_execute_run_marks_failed_on_unexpected_exception_and_keeps_partial(tmp_path: Path) -> None:
    class FailingSecondClient(FakeSarvamClient):
        def synthesize(self, *, text, language_code, model, speaker, dict_id=None):
            if self.synth_calls >= 1:
                raise RuntimeError("Simulated upstream STT timeout")
            return super().synthesize(
                text=text, language_code=language_code, model=model, speaker=speaker, dict_id=dict_id
            )

    cfg = Settings(_env_file=None, SARVAM_API_KEY="sk_mock", TONEOPS_SESSION_CREDIT_CAP=80.0)
    client = TestClient(create_app(cfg, voice_client=FailingSecondClient(), audio_root=tmp_path))
    created = client.post(
        "/v1/runs",
        json={
            "title": "Partial failure safety test",
            "packs": [],
            "models": ["bulbul:v4-flash"],
            "speaker": "aparna_en_companion",
            "creditCap": 10.0,
            "customCases": [
                {"text": "Your EMI is ₹1,840.", "language": "en-IN", "pack": "banking"},
                {"text": "Your OTP is 004190.", "language": "en-IN", "pack": "banking"},
            ],
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]

    exec_resp = client.post(f"/v1/runs/{run_id}/execute")
    assert exec_resp.status_code == 502
    fetched = client.get(f"/v1/runs/{run_id}")
    assert fetched.status_code == 200
    body = fetched.json()
    assert body["status"] == "failed"
    assert body["completedCases"] == 1
    assert len(body["items"]) == 1


def test_execute_run_is_idempotent_when_completed(tmp_path: Path) -> None:
    fake = FakeSarvamClient()
    cfg = Settings(_env_file=None, SARVAM_API_KEY="sk_mock", TONEOPS_SESSION_CREDIT_CAP=80.0)
    client = TestClient(create_app(cfg, voice_client=fake, audio_root=tmp_path))
    created = client.post(
        "/v1/runs",
        json={
            "title": "Idempotent run test",
            "packs": ["banking"],
            "models": ["bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 10.0,
            "languages": ["hi-IN"],
            "maxCases": 1,
        },
    )
    run_id = created.json()["id"]
    first = client.post(f"/v1/runs/{run_id}/execute")
    assert first.status_code == 200
    assert fake.synth_calls == 1
    second = client.post(f"/v1/runs/{run_id}/execute")
    assert second.status_code == 200
    assert fake.synth_calls == 1
