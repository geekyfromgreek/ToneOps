"""Offline tests for optional Langfuse tracer and Saaras keyterms sanitization."""

from toneops.pipeline import sanitize_keyterms
from toneops.tracing import ToneOpsTracer


def test_tracer_noop_fallback_records_events() -> None:
    tracer = ToneOpsTracer(public_key=None, secret_key=None)
    assert tracer.backend == "noop"
    ok = tracer.record_eval(
        trace_id="tr-001",
        case_id="ADV-DATE-SLASH-EN",
        model="bulbul:v4-flash",
        language="en-IN",
        verdict="block",
        trust_score=78.5,
        attribution="template_ambiguity",
        ttfa_ms=610,
        cost_credits=0.18,
    )
    assert ok is True
    stats = tracer.stats()
    assert stats["backend"] == "noop"
    assert stats["eventsRecorded"] == 1
    assert stats["lastTraceId"] == "tr-001"


def test_sanitize_keyterms_limits_and_deduplicates() -> None:
    terms = ["IFSC", "SBIN0001234", "ifsc", "  ", "A" * 80] + [f"term{i}" for i in range(60)]
    cleaned = sanitize_keyterms(terms)
    assert len(cleaned) == 50
    assert cleaned[0] == "IFSC"
    assert cleaned[1] == "SBIN0001234"
    assert len(cleaned[2]) == 64


def test_live_sarvam_voice_client_methods_intact() -> None:
    from toneops.pipeline import LiveSarvamVoiceClient

    for method in ("synthesize", "transcribe_dual", "propose_repair", "judge_semantic"):
        assert callable(getattr(LiveSarvamVoiceClient, method, None)), f"Missing {method}"


def test_wrap_mulaw_as_wav_header_and_duration() -> None:
    import struct

    from toneops.external_audit import validate_audio_bytes
    from toneops.pipeline import _estimate_wav_duration, wrap_mulaw_as_wav

    # 8,000 raw PCMU bytes at 8 kHz = exactly 1.0 second.
    raw_pcmu = b"\xff" * 8000
    wrapped = wrap_mulaw_as_wav(raw_pcmu, sample_rate=8000)
    assert len(wrapped) == 44 + len(raw_pcmu)
    assert wrapped[:4] == b"RIFF"
    assert wrapped[8:12] == b"WAVE"
    audio_fmt, channels, sample_rate, byte_rate, block_align, bits = struct.unpack_from(
        "<HHIIHH", wrapped, 20
    )
    assert audio_fmt == 7  # WAVE_FORMAT_MULAW
    assert channels == 1
    assert sample_rate == 8000
    assert byte_rate == 8000
    assert block_align == 1
    assert bits == 8
    assert _estimate_wav_duration(wrapped) == 1.0
    assert validate_audio_bytes(wrapped) == ".wav"
    # Idempotent when given an already-wrapped WAV payload.
    assert wrap_mulaw_as_wav(wrapped, sample_rate=8000) == wrapped


def test_tracer_uses_langfuse_v5_observation_and_scores() -> None:
    from contextlib import nullcontext

    calls: dict[str, list] = {"obs": [], "scores": [], "flushed": []}

    class _FakeLangfuseV5:
        def create_trace_id(self, *, seed: str | None = None) -> str:
            return f"otel-{seed}"

        def start_as_current_observation(self, **kwargs):
            calls["obs"].append(kwargs)
            return nullcontext(object())

        def create_score(self, **kwargs):
            calls["scores"].append(kwargs)

        def flush(self):
            calls["flushed"].append(True)

    tracer = ToneOpsTracer(client=_FakeLangfuseV5(), host="https://cloud.langfuse.com")
    assert tracer.backend == "langfuse"
    ok = tracer.record_eval(
        trace_id="tr-v5-001",
        case_id="ADV-DATE-SLASH-EN",
        model="beta-voice",
        language="gu-IN",
        verdict="block",
        trust_score=62.5,
        attribution="template_ambiguity",
        ttfa_ms=1120,
        cost_credits=0.19,
    )
    assert ok is True
    assert len(calls["obs"]) == 1
    assert calls["obs"][0]["as_type"] == "evaluator"
    assert calls["obs"][0]["level"] == "ERROR"
    assert calls["obs"][0]["trace_context"] == {"trace_id": "otel-tr-v5-001"}
    score_names = {s["name"] for s in calls["scores"]}
    assert score_names == {"prama5l_trust_score", "prama5l_verdict"}
    assert tracer.stats()["lastTraceId"] == "otel-tr-v5-001"
    tracer.flush()
    assert calls["flushed"] == [True]
