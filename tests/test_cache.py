"""Unit tests for the ToneOps Redis cache proxy and memory fallback."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from toneops.cache import (
    DEFAULT_LOOKUP_DEADLINE_MS,
    VoiceEvalCache,
    are_cache_texts_fact_safe,
    make_cache_key,
    normalize_tts_text_for_cache,
)
from toneops.config import Settings
from toneops.main import create_app
from toneops.pipeline import SynthesisResult, TranscriptionResult


def test_make_cache_key_stability_and_separation() -> None:
    base = make_cache_key(
        kind="tts",
        text="Namaste, aapka order ready hai.",
        language="hi-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        dict_id="dict-a",
    )
    same = make_cache_key(
        kind="TTS",
        text="Namaste, aapka order ready hai.",
        language=" hi-IN ",
        speaker="meera",
        model="bulbul:v4-flash",
        dict_id="dict-a",
    )
    assert base == same

    diff_dict = make_cache_key(
        kind="tts",
        text="Namaste, aapka order ready hai.",
        language="hi-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        dict_id="dict-b",
    )
    diff_model = make_cache_key(
        kind="tts",
        text="Namaste, aapka order ready hai.",
        language="hi-IN",
        speaker="meera",
        model="bulbul:v3",
        dict_id="dict-a",
    )
    diff_speaker = make_cache_key(
        kind="tts",
        text="Namaste, aapka order ready hai.",
        language="hi-IN",
        speaker="arjun",
        model="bulbul:v4-flash",
        dict_id="dict-a",
    )
    diff_language = make_cache_key(
        kind="tts",
        text="Namaste, aapka order ready hai.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        dict_id="dict-a",
    )
    assert len({base, diff_dict, diff_model, diff_speaker, diff_language}) == 5


def test_make_cache_key_telephony_sample_rate_and_codec_separation() -> None:
    studio = make_cache_key(
        kind="tts",
        text="Your OTP is 482190.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        speech_sample_rate=22050,
        output_audio_codec="wav",
    )
    telephony_8k = make_cache_key(
        kind="tts",
        text="Your OTP is 482190.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        speech_sample_rate=8000,
        output_audio_codec="wav",
    )
    telephony_mulaw = make_cache_key(
        kind="tts",
        text="Your OTP is 482190.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        speech_sample_rate=8000,
        output_audio_codec="mulaw",
    )
    case_insensitive_codec = make_cache_key(
        kind="tts",
        text="Your OTP is 482190.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
        speech_sample_rate=8000,
        output_audio_codec=" MULAW ",
    )
    default_key = make_cache_key(
        kind="tts",
        text="Your OTP is 482190.",
        language="en-IN",
        speaker="meera",
        model="bulbul:v4-flash",
    )
    assert len({studio, telephony_8k, telephony_mulaw, default_key}) == 4
    assert telephony_mulaw == case_insensitive_codec


def test_make_cache_key_stt_mode_and_collision_resistance() -> None:
    verbatim = make_cache_key(
        kind="stt",
        text="audio-sha256",
        language="hi-IN",
        model="saaras:v4",
        mode="verbatim",
    )
    codemix = make_cache_key(
        kind="stt",
        text="audio-sha256",
        language="hi-IN",
        model="saaras:v4",
        mode="codemix",
    )
    assert verbatim != codemix

    # Delimiter characters inside fields must not collide across field boundaries.
    k1 = make_cache_key(kind="tts", text="hi", speaker="a|b", model="c")
    k2 = make_cache_key(kind="tts", text="hi", speaker="a", model="b|c")
    assert k1 != k2


def test_memory_fallback_hits_misses_and_stats() -> None:
    cache = VoiceEvalCache(redis_url=None)
    assert cache.backend == "memory"

    tts_key = make_cache_key(kind="tts", text="Hello", language="en-IN", speaker="anushka")
    stt_key = make_cache_key(kind="stt", text="audio-1", language="en-IN", model="saaras:v4")

    assert cache.get_bytes(tts_key) is None  # miss 1
    cache.set_bytes(tts_key, b"RIFFfakewav", ttl_sec=60)
    assert cache.get_bytes(tts_key) == b"RIFFfakewav"  # hit 1 (tts: 0.15)
    assert cache.get_bytes(tts_key) == b"RIFFfakewav"  # hit 2 (tts: 0.15)

    payload = {"transcript": "Hello world", "confidence": 0.98}
    cache.set_json(stt_key, payload, ttl_sec=60)
    assert cache.get_json(stt_key) == payload  # hit 3 (stt: 0.05)

    stats = cache.stats()
    assert stats["backend"] == "memory"
    assert stats["hits"] == 3
    assert stats["misses"] == 1
    assert stats["hitRate"] == 0.75
    assert stats["entries"] == 2
    assert stats["estimatedCreditsSaved"] == pytest.approx(0.35)


def test_memory_ttl_expiration_and_lru_eviction() -> None:
    cache = VoiceEvalCache(redis_url=None, max_entries=2)

    k1 = make_cache_key(kind="tts", text="one")
    k2 = make_cache_key(kind="tts", text="two")
    k3 = make_cache_key(kind="tts", text="three")

    cache.set_bytes(k1, b"1", ttl_sec=60)
    cache.set_bytes(k2, b"2", ttl_sec=60)
    # Touch k1 so k2 becomes least recently used.
    assert cache.get_bytes(k1) == b"1"
    cache.set_bytes(k3, b"3", ttl_sec=60)

    assert cache.get_bytes(k2) is None
    assert cache.get_bytes(k1) == b"1"
    assert cache.get_bytes(k3) == b"3"

    # Non-positive TTL deletes the entry.
    cache.set_bytes(k1, b"1", ttl_sec=0)
    assert cache.get_bytes(k1) is None

    # Short TTL expires via monotonic clock.
    now = time.monotonic()
    with patch("toneops.cache.time.monotonic", return_value=now):
        cache.set_bytes(k3, b"temp", ttl_sec=5)
    with patch("toneops.cache.time.monotonic", return_value=now + 6.0):
        assert cache.get_bytes(k3) is None
        assert cache.stats()["entries"] == 0


def test_memory_cache_thread_safety() -> None:
    cache = VoiceEvalCache(redis_url=None, max_entries=100)

    def worker(worker_id: int) -> None:
        for i in range(25):
            key = make_cache_key(kind="tts", text=f"w{worker_id}-item{i}")
            payload = f"val-{worker_id}-{i}".encode()
            cache.set_bytes(key, payload, ttl_sec=60)
            assert cache.get_bytes(key) == payload

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(worker, idx) for idx in range(4)]
        for future in futures:
            future.result()

    stats = cache.stats()
    assert stats["backend"] == "memory"
    assert stats["hits"] == 100
    assert stats["entries"] == 100


def test_unreachable_redis_url_falls_back_gracefully() -> None:
    # Use a closed local port so the fallback is fast and deterministic.
    cache = VoiceEvalCache(
        redis_url="redis://127.0.0.1:1/0",
        connect_timeout_sec=0.2,
        socket_timeout_sec=0.2,
    )
    assert cache.backend == "memory"

    key = make_cache_key(kind="tts", text="fallback-check", language="hi-IN")
    cache.set_bytes(key, b"audio-bytes", ttl_sec=30)
    assert cache.get_bytes(key) == b"audio-bytes"

    stats = cache.stats()
    assert stats["backend"] == "memory"
    assert stats["hits"] == 1
    assert stats["misses"] == 0
    assert stats["entries"] == 1
    assert stats["estimatedCreditsSaved"] == pytest.approx(0.15)
    assert stats["lookupDeadlineMs"] == DEFAULT_LOOKUP_DEADLINE_MS
    assert stats["deadlineTimeouts"] == 0
    assert stats["errors"] == 0


def test_tts_normalization_folds_case_whitespace_markdown_and_indic_digits() -> None:
    plain = "your emi is ₹1,840 and otp is 048219."
    markdown_and_indic = "  **Your**   EMI is  *₹१,८४०*  and `OTP` is ०४८२१९.  "
    assert normalize_tts_text_for_cache(markdown_and_indic) == plain
    assert are_cache_texts_fact_safe(plain, markdown_and_indic) is True

    k_plain = make_cache_key(
        kind="tts",
        text=plain,
        language="hi-IN",
        speaker="ishita_hi_banking",
        model="bulbul:v4-flash",
    )
    k_norm = make_cache_key(
        kind="tts",
        text=markdown_and_indic,
        language="hi-IN",
        speaker="ishita_hi_banking",
        model="bulbul:v4-flash",
    )
    assert k_plain == k_norm

    # Heading / blockquote / underscore emphasis / link label fold cleanly.
    k_head = make_cache_key(kind="tts", text="# _Reminder:_ [Pay now](https://example.com) ₹500.")
    k_base = make_cache_key(kind="tts", text="reminder: pay now ₹500.")
    assert k_head == k_base

    # Emotion/sound tags, negative numbers, and word-internal underscores stay intact.
    assert "<happy>" in normalize_tts_text_for_cache("<happy> Hello!")
    assert "[laugh]" in normalize_tts_text_for_cache("[LAUGH] Hello!")
    assert "-500" in normalize_tts_text_for_cache("Balance is -500.")
    assert "dict_id" in normalize_tts_text_for_cache("Use dict_id override.")
    assert "2*3" in normalize_tts_text_for_cache("Result is 2*3.")


@pytest.mark.parametrize(
    ("text_a", "text_b"),
    [
        # Numbers & leading zeros & signs & decimals
        ("Your balance is ₹500.", "Your balance is ₹5000."),
        ("Your OTP is 004190.", "Your OTP is 4190."),
        ("Take 0.5 mg daily.", "Take 5 mg daily."),
        ("Balance change is -500.", "Balance change is 500."),
        ("Code is 1.840.", "Code is 1840."),
        # Amounts / currency symbols / Indian shorthand units
        ("Your EMI is ₹1,840.", "Your EMI is ₹1,841."),
        ("Your EMI is ₹1,840.", "Your EMI is $1,840."),
        ("Your refund is ₹1.5L.", "Your refund is ₹1.5Cr."),
        ("Your fee is 500 rupees.", "Your fee is 5000 rupees."),
        # Dates (including day/month flips and month words)
        ("Due on 3/11.", "Due on 4/11."),
        ("Due on 3/11.", "Due on 11/3."),
        ("Due on 2026-12-01.", "Due on 2026-12-02."),
        ("Due on 3 Nov.", "Due on 3 Dec."),
        ("आपकी तारीख 3 नवंबर है।", "आपकी तारीख 4 नवंबर है।"),
        # Negations (English + Indic scripts)
        ("Payment is approved.", "Payment is not approved."),
        ("Do pay the EMI today.", "Don't pay the EMI today."),
        ("Payment received.", "Payment never received."),
        ("आपका भुगतान सफल है।", "आपका भुगतान सफल नहीं है।"),
        ("तुमचे पेमेंट झाले आहे.", "तुमचे पेमेंट नाही झाले."),
        ("பணம் கிடைத்தது.", "பணம் கிடைக்கவில்லை."),
        # Question mark / interrogative prosody
        ("Your OTP is 482190.", "Your OTP is 482190?"),
        ("We can proceed.", "We can proceed?"),
        ("We can proceed?", "We can proceed??"),
        ("We can proceed.", "We can proceed？"),
    ],
)
def test_tts_cache_refuses_fact_collisions(text_a: str, text_b: str) -> None:
    assert are_cache_texts_fact_safe(text_a, text_b) is False
    ka = make_cache_key(
        kind="tts",
        text=text_a,
        language="hi-IN",
        speaker="ishita_hi_banking",
        model="bulbul:v4-flash",
    )
    kb = make_cache_key(
        kind="tts",
        text=text_b,
        language="hi-IN",
        speaker="ishita_hi_banking",
        model="bulbul:v4-flash",
    )
    assert ka != kb


def test_lookup_deadline_timeout_and_error_degrade_to_miss() -> None:
    class _SlowRedis:
        def get(self, _key: str) -> bytes:
            time.sleep(0.25)
            return b"too-late"

    cache = VoiceEvalCache(redis_url=None, lookup_deadline_ms=20.0)
    cache._redis = _SlowRedis()  # type: ignore[assignment]
    cache._backend = "redis"

    t0 = time.perf_counter()
    assert cache.get_bytes("toneops:v1:tts:slow") is None
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 150.0
    # Single transient timeout must not demote Redis immediately.
    assert cache.backend == "redis"

    # Two more consecutive timeouts demote to memory fallback.
    assert cache.get_bytes("toneops:v1:tts:slow2") is None
    assert cache.get_bytes("toneops:v1:tts:slow3") is None
    assert cache.backend == "memory"

    stats = cache.stats()
    assert stats["misses"] == 3
    assert stats["deadlineTimeouts"] == 3
    assert stats["hits"] == 0

    # Unexpected error on Redis lookup degrades cleanly to miss.
    class _BrokenRedis:
        def get(self, _key: str) -> bytes:
            raise RuntimeError("boom")

        def dbsize(self) -> int:
            return 0

    cache2 = VoiceEvalCache(redis_url=None, lookup_deadline_ms=20.0)
    cache2._redis = _BrokenRedis()  # type: ignore[assignment]
    cache2._backend = "redis"
    assert cache2.get_bytes("toneops:v1:tts:err") is None
    stats2 = cache2.stats()
    assert stats2["errors"] == 1
    assert stats2["misses"] == 1

    # Non-positive deadline degrades immediately to timeout miss.
    assert cache2.get_bytes("toneops:v1:tts:zero", deadline_ms=0.0) is None
    assert cache2.stats()["deadlineTimeouts"] == 1


def test_live_routes_use_app_state_cache_and_report_real_stats(tmp_path: Path) -> None:
    class _CountingVoiceClient:
        def __init__(self) -> None:
            self.synth_calls = 0
            self.stt_calls = 0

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
            return SynthesisResult(
                audio_bytes=b"RIFF" + b"\x00" * 4000,
                latency_ms=180,
                duration_sec=1.5,
            )

        def transcribe_dual(self, *, audio_path: Path, language_code: str) -> TranscriptionResult:
            self.stt_calls += 1
            return TranscriptionResult(
                verbatim="Your EMI is ₹1840.",
                codemix="Your EMI is ₹1840.",
                word_timestamps=None,
            )

        def propose_repair(self, *, expected_text: str, heard_text: str, failed_reason: str) -> str:
            return "Your EMI is Rs 1840."

    fake = _CountingVoiceClient()
    cfg = Settings(_env_file=None, SARVAM_API_KEY="sk_mock", TONEOPS_SESSION_CREDIT_CAP=80.0)
    client = TestClient(create_app(cfg, voice_client=fake, audio_root=tmp_path / "audio"))

    def _run_custom(text: str) -> dict:
        created = client.post(
            "/v1/runs",
            json={
                "title": "Cache wiring test",
                "packs": [],
                "models": ["bulbul:v4-flash"],
                "speaker": "aparna_en_companion",
                "creditCap": 10.0,
                "customCases": [{"text": text, "language": "en-IN", "pack": "banking"}],
            },
        )
        assert created.status_code == 201
        run_id = created.json()["id"]
        executed = client.post(f"/v1/runs/{run_id}/execute")
        assert executed.status_code == 200
        return executed.json()

    # Run 1: miss, calls synthesize once.
    r1 = _run_custom("Your EMI is ₹1,840.")
    assert fake.synth_calls == 1
    cost_miss = r1["items"][0]["costCredits"]

    # Run 2: same fact with markdown/case/Indic digit variation -> TTS cache HIT!
    r2 = _run_custom("**your**   EMI is ₹१,८४०.")
    assert fake.synth_calls == 1
    cost_hit = r2["items"][0]["costCredits"]
    assert cost_hit < cost_miss

    # Run 3: different amount -> MUST miss and synthesize again!
    _run_custom("Your EMI is ₹1,841.")
    assert fake.synth_calls == 2

    # Run 4: negation added -> MUST miss and synthesize again!
    _run_custom("Your EMI is not ₹1,840.")
    assert fake.synth_calls == 3

    # Retest-adhoc caches rewritten TTS across repeat calls.
    re1 = client.post(
        "/v1/retest-adhoc",
        json={
            "inputText": "Your EMI is ₹1,840.",
            "language": "en-IN",
            "model": "bulbul:v4-flash",
            "speaker": "aparna_en_companion",
        },
    )
    assert re1.status_code == 200
    assert fake.synth_calls == 4
    re2 = client.post(
        "/v1/retest-adhoc",
        json={
            "inputText": "Your EMI is ₹1,840.",
            "language": "en-IN",
            "model": "bulbul:v4-flash",
            "speaker": "aparna_en_companion",
        },
    )
    assert re2.status_code == 200
    assert fake.synth_calls == 4

    # /v1/audit-audio caches dual STT by audio SHA-256.
    wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 64
    aud1 = client.post(
        "/v1/audit-audio",
        files={"file": ("clip.wav", wav_bytes, "audio/wav")},
        data={"expectedText": "Your EMI is ₹1,840.", "language": "en-IN", "pack": "banking"},
    )
    assert aud1.status_code == 200
    assert aud1.json()["cacheHit"] is False
    assert fake.stt_calls == 7  # 6 eval/retest calls + 1 upload

    aud2 = client.post(
        "/v1/audit-audio",
        files={"file": ("clip.wav", wav_bytes, "audio/wav")},
        data={"expectedText": "Your EMI is ₹1,840.", "language": "en-IN", "pack": "banking"},
    )
    assert aud2.status_code == 200
    assert aud2.json()["cacheHit"] is True
    assert fake.stt_calls == 7

    # /v1/cache/stats reports real hits, misses, and credits saved (2 TTS hits + 1 STT hit = 0.35).
    stats = client.get("/v1/cache/stats").json()
    assert stats["hits"] == 3
    assert stats["misses"] == 5
    assert stats["hitRate"] == pytest.approx(3 / 8, abs=1e-4)
    assert stats["estimatedCreditsSaved"] == pytest.approx(0.35)
