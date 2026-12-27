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
