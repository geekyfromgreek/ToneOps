"""Unit tests for the per-(provider, model) circuit breaker."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from toneops.credit_breaker import CreditBreaker
from toneops.model_breaker import ModelCircuitBreaker
from toneops.packs import EvalCaseSpec
from toneops.pipeline import SynthesisResult, TranscriptionResult, evaluate_case


class _FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_closed_to_open_to_half_open_to_closed() -> None:
    clock = _FakeClock()
    breaker = ModelCircuitBreaker(
        failure_threshold=3,
        recovery_timeout_sec=30.0,
        half_open_max_probes=1,
        half_open_success_threshold=1,
        slow_latency_ms=2500,
        clock=clock,
    )

    key = ("sarvam", "bulbul:v4-flash")
    assert breaker.state(*key) == "closed"
    assert breaker.allow_request(*key) is True

    # Two failures keep it closed; a clean success resets the streak.
    assert breaker.record_failure(*key, reason="http_503") == "closed"
    assert breaker.record_failure(*key, reason="http_503") == "closed"
    assert breaker.record_success(*key, latency_ms=420) == "closed"
    assert breaker.snapshot()["sarvam/bulbul:v4-flash"]["consecutiveFailures"] == 0

    # Three consecutive failures trip closed -> open.
    assert breaker.record_failure(*key, reason="http_500") == "closed"
    assert breaker.record_failure(*key, reason="timeout") == "closed"
    assert breaker.record_failure(*key, reason="http_502") == "open"
    assert breaker.allow_request(*key) is False

    # Before cooldown completes, stays open.
    clock.advance(29.9)
    assert breaker.state(*key) == "open"
    assert breaker.allow_request(*key) is False

    # At cooldown boundary, transitions to half_open and allows exactly one probe.
    clock.advance(0.1)
    assert breaker.state(*key) == "half_open"
    assert breaker.allow_request(*key) is True
    assert breaker.allow_request(*key) is False  # concurrent probe blocked

    # Clean probe closes the circuit again.
    assert breaker.record_success(*key, latency_ms=500) == "closed"
    assert breaker.allow_request(*key) is True
    snap = breaker.snapshot()["sarvam/bulbul:v4-flash"]
    assert snap["state"] == "closed"
    assert snap["consecutiveFailures"] == 0
    assert snap["timeoutSpikes"] == 1
    assert snap["lastReason"] is None


def test_half_open_probe_failure_reopens_breaker() -> None:
    clock = _FakeClock()
    breaker = ModelCircuitBreaker(
        failure_threshold=1,
        recovery_timeout_sec=10.0,
        clock=clock,
    )
    key = ("sarvam", "bulbul:v3")
    assert breaker.record_failure(*key, reason="timeout") == "open"

    clock.advance(10.0)
    assert breaker.allow_request(*key) is True
    assert breaker.state(*key) == "half_open"
    assert breaker.record_failure(*key, reason="timeout") == "open"
    assert breaker.allow_request(*key) is False

    # Another cooldown enables a fresh probe.
    clock.advance(10.0)
    assert breaker.allow_request(*key) is True
    assert breaker.record_success(*key, latency_ms=300) == "closed"


def test_slow_latency_counts_as_timeout_spike_and_isolates_models() -> None:
    breaker = ModelCircuitBreaker(failure_threshold=2, slow_latency_ms=2000)

    assert breaker.record_success("sarvam", "bulbul:v4-flash", latency_ms=2000) == "closed"
    assert breaker.record_success("sarvam", "bulbul:v4-flash", latency_ms=2800) == "open"

    # Unrelated model / provider remain completely unaffected.
    assert breaker.state("sarvam", "bulbul:v3") == "closed"
    assert breaker.state("secondary", "google-cloud-tts") == "closed"

    picked = breaker.select_candidate(
        [
            ("sarvam", "bulbul:v4-flash"),
            ("sarvam", "bulbul:v3"),
            ("secondary", "google-cloud-tts"),
        ]
    )
    assert picked == ("sarvam", "bulbul:v3")

    # Trip Level 1 fallback -> selects Level 2 cross-provider.
    breaker.record_failure("sarvam", "bulbul:v3", reason="http_429")
    breaker.record_failure("sarvam", "bulbul:v3", reason="http_429")
    picked2 = breaker.select_candidate(
        [
            ("sarvam", "bulbul:v4-flash"),
            ("sarvam", "bulbul:v3"),
            ("secondary", "google-cloud-tts"),
        ]
    )
    assert picked2 == ("secondary", "google-cloud-tts")

    snap = breaker.snapshot()["sarvam/bulbul:v4-flash"]
    assert snap["timeoutSpikes"] == 2
    assert snap["lastReason"] == "timeout_spike"

    # Reset single key without wiping others.
    breaker.reset("sarvam", "bulbul:v4-flash")
    assert breaker.state("sarvam", "bulbul:v4-flash") == "closed"
    assert breaker.state("sarvam", "bulbul:v3") == "open"


def test_invalid_inputs_and_thread_safety() -> None:
    with pytest.raises(ValueError):
        ModelCircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError):
        ModelCircuitBreaker(recovery_timeout_sec=-1.0)
    with pytest.raises(ValueError):
        ModelCircuitBreaker(slow_latency_ms=0)

    breaker = ModelCircuitBreaker(failure_threshold=500)
    with pytest.raises(ValueError):
        breaker.state("", "bulbul:v3")
    with pytest.raises(ValueError):
        breaker.reset("sarvam")

    def worker(idx: int) -> None:
        for i in range(50):
            if (idx + i) % 2 == 0:
                breaker.record_failure("sarvam", "bulbul:v4-flash", reason="error")
            else:
                breaker.record_success("sarvam", "bulbul:v4-flash", latency_ms=200)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in [pool.submit(worker, i) for i in range(4)]:
            f.result()

    snap = breaker.snapshot()["sarvam/bulbul:v4-flash"]
    assert snap["totalSuccesses"] + snap["totalFailures"] == 200


def test_evaluate_case_updates_model_breaker(tmp_path: Path) -> None:
    class _SlowThenFailClient:
        def __init__(self) -> None:
            self.calls = 0

        def synthesize(self, *, text, language_code, model, speaker, dict_id=None):
            self.calls += 1
            if self.calls == 2:
                raise TimeoutError("Upstream TTS timeout")
            return SynthesisResult(audio_bytes=b"RIFF" + b"\x00" * 500, latency_ms=3000, duration_sec=1.0)

        def transcribe_dual(self, *, audio_path, language_code):
            return TranscriptionResult(
                verbatim="Your EMI is ₹1840.",
                codemix="Your EMI is ₹1840.",
                word_timestamps=None,
            )

        def propose_repair(self, *, expected_text, heard_text, failed_reason):
            return expected_text

    spec = EvalCaseSpec(
        case_id="MB-1",
        pack="banking",
        language="en-IN",
        text="Your EMI is ₹1,840.",
        entities=[],
    )
    m_breaker = ModelCircuitBreaker(failure_threshold=2, slow_latency_ms=2500)
    cb = CreditBreaker(session_cap=50.0)
    client = _SlowThenFailClient()

    evaluate_case(
        run_id="r1",
        spec=spec,
        model="bulbul:v4-flash",
        speaker="aparna_en_companion",
        client=client,
        breaker=cb,
        audio_root=tmp_path,
        model_breaker=m_breaker,
    )
    assert m_breaker.state("sarvam", "bulbul:v4-flash") == "closed"
    assert m_breaker.snapshot()["sarvam/bulbul:v4-flash"]["timeoutSpikes"] == 1

    with pytest.raises(TimeoutError):
        evaluate_case(
            run_id="r2",
            spec=spec,
            model="bulbul:v4-flash",
            speaker="aparna_en_companion",
            client=client,
            breaker=cb,
            audio_root=tmp_path,
            model_breaker=m_breaker,
        )
    assert m_breaker.state("sarvam", "bulbul:v4-flash") == "open"
    assert m_breaker.snapshot()["sarvam/bulbul:v4-flash"]["timeoutSpikes"] == 2
