"""Unit tests for the ToneOps Redis cache proxy and memory fallback."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest

from toneops.cache import VoiceEvalCache, make_cache_key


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
