"""Redis cache proxy with automatic thread-safe in-memory LRU/TTL fallback.

Caches deterministic voice evaluation artifacts (synthesized TTS audio bytes,
STT transcript JSON payloads, and judge/evaluator outputs) keyed by canonical
SHA-256 hashes of their request parameters.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any

import redis

logger = logging.getLogger(__name__)

DEFAULT_TTL_SEC = 86400
DEFAULT_MAX_ENTRIES = 512
DEFAULT_KEY_PREFIX = "toneops:v1"
DEFAULT_CREDIT_SAVING_PER_HIT = 0.15

_DEFAULT_CREDIT_SAVINGS_BY_KIND: dict[str, float] = {
    "tts": 0.15,
    "stt": 0.05,
    "llm": 0.20,
}


def make_cache_key(
    kind: str,
    text: str = "",
    language: str = "",
    speaker: str = "",
    model: str = "",
    dict_id: str = "",
    mode: str | None = None,
    speech_sample_rate: int | None = None,
    output_audio_codec: str | None = None,
    *,
    prefix: str = DEFAULT_KEY_PREFIX,
) -> str:
    """Build a canonical SHA-256 cache key for voice evaluation operations.

    Uses length-unambiguous JSON serialization so delimiter characters inside
    any field cannot collide with another field combination. Includes optional
    `speech_sample_rate` and `output_audio_codec` so cached studio WAV bytes
    are never served for telephony (e.g. 8 kHz / mulaw) requests.
    """
    kind_norm = str(kind or "generic").strip().lower() or "generic"
    payload = {
        "kind": kind_norm,
        "text": str(text or ""),
        "language": str(language or "").strip(),
        "speaker": str(speaker or "").strip(),
        "model": str(model or "").strip(),
        "dict_id": str(dict_id or "").strip(),
        "mode": "" if mode is None else str(mode).strip(),
        "speech_sample_rate": "" if speech_sample_rate is None else str(int(speech_sample_rate)),
        "output_audio_codec": (
            "" if output_audio_codec is None else str(output_audio_codec).strip().lower()
        ),
    }
    canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    prefix_norm = str(prefix or "").strip().strip(":")
    if prefix_norm:
        return f"{prefix_norm}:{kind_norm}:{digest}"
    return f"{kind_norm}:{digest}"


def _extract_kind_from_key(key: str) -> str:
    """Extract the normalized operation kind from a canonical cache key if present."""
    parts = key.split(":")
    if len(parts) >= 2:
        return parts[-2].strip().lower()
    return ""


class VoiceEvalCache:
    """Cache proxy backed by Redis when reachable, else an in-memory LRU/TTL dict.

    All public methods are thread-safe and never raise on Redis connectivity
    failures.
    """

    def __init__(
        self,
        redis_url: str | None = None,
        *,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        default_ttl_sec: int = DEFAULT_TTL_SEC,
        connect_timeout_sec: float = 4.0,
        socket_timeout_sec: float = 4.0,
        credit_per_hit: float = DEFAULT_CREDIT_SAVING_PER_HIT,
        credit_savings_by_kind: dict[str, float] | None = None,
    ) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be greater than 0")
        self._max_entries = max_entries
        self._default_ttl_sec = default_ttl_sec
        self._credit_per_hit = max(0.0, float(credit_per_hit))
        self._credit_savings_by_kind = (
            dict(_DEFAULT_CREDIT_SAVINGS_BY_KIND)
            if credit_savings_by_kind is None
            else {k.strip().lower(): max(0.0, float(v)) for k, v in credit_savings_by_kind.items()}
        )

        self._lock = threading.Lock()
        self._memory: OrderedDict[str, tuple[bytes, float]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._estimated_credits_saved = 0.0

        self._redis: redis.Redis | None = None
        self._backend = "memory"
        self._init_redis(
            redis_url,
            connect_timeout_sec=connect_timeout_sec,
            socket_timeout_sec=socket_timeout_sec,
        )

    def _init_redis(
        self,
        redis_url: str | None,
        *,
        connect_timeout_sec: float,
        socket_timeout_sec: float,
    ) -> None:
        cleaned_url = (redis_url or "").strip().strip('"').strip("'")
        if not cleaned_url:
            return
        # Gracefully handle accidental copy-paste of `redis-cli --tls -u redis://...`
        if cleaned_url.startswith("redis-cli"):
            wants_tls = "--tls" in cleaned_url
            parts = cleaned_url.split()
            for token in reversed(parts):
                if token.startswith(("rediss://", "redis://")):
                    cleaned_url = token.strip('"').strip("'")
                    if wants_tls and cleaned_url.startswith("redis://"):
                        cleaned_url = "rediss://" + cleaned_url[len("redis://") :]
                    break
        redacted_url = (
            cleaned_url.split("@", 1)[-1] if "@" in cleaned_url else cleaned_url
        )
        try:
            client = redis.Redis.from_url(
                cleaned_url,
                decode_responses=False,
                socket_connect_timeout=connect_timeout_sec,
                socket_timeout=socket_timeout_sec,
            )
            client.ping()
            self._redis = client
            self._backend = "redis"
        except (redis.RedisError, OSError, ValueError) as exc:
            logger.warning(
                "Redis unavailable at %s; falling back to memory cache: %s",
                redacted_url,
                exc,
            )
            self._redis = None
            self._backend = "memory"

    @property
    def backend(self) -> str:
        """Return the active cache backend name ('redis' or 'memory')."""
        with self._lock:
            return self._backend

    def _credit_value_for_key(self, key: str) -> float:
        kind = _extract_kind_from_key(key)
        return self._credit_savings_by_kind.get(kind, self._credit_per_hit)

    def _demote_to_memory(self, exc: Exception) -> None:
        with self._lock:
            if self._backend == "redis":
                logger.warning("Redis operation failed; switching to memory fallback: %s", exc)
            self._redis = None
            self._backend = "memory"

    def _prune_expired_locked(self, now: float) -> None:
        expired_keys = [k for k, (_, expires_at) in self._memory.items() if expires_at <= now]
        for k in expired_keys:
            self._memory.pop(k, None)

    def _record_hit_locked(self, key: str) -> None:
        self._hits += 1
        self._estimated_credits_saved += self._credit_value_for_key(key)

    def _record_miss_locked(self) -> None:
        self._misses += 1

    def get_bytes(self, key: str) -> bytes | None:
        """Fetch raw bytes for `key`, or return None on miss or expiration."""
        client = self._redis
        if client is not None and self._backend == "redis":
            try:
                value = client.get(key)
            except (redis.RedisError, OSError) as exc:
                self._demote_to_memory(exc)
            else:
                with self._lock:
                    if value is None:
                        self._record_miss_locked()
                        return None
                    self._record_hit_locked(key)
                    return bytes(value)

        now = time.monotonic()
        with self._lock:
            entry = self._memory.get(key)
            if entry is None:
                self._record_miss_locked()
                return None
            payload, expires_at = entry
            if expires_at <= now:
                self._memory.pop(key, None)
                self._record_miss_locked()
                return None
            self._memory.move_to_end(key)
            self._record_hit_locked(key)
            return payload

    def set_bytes(self, key: str, value: bytes, ttl_sec: int = DEFAULT_TTL_SEC) -> None:
        """Store raw bytes under `key` with a TTL in seconds."""
        if not isinstance(value, (bytes, bytearray, memoryview)):
            raise TypeError("value must be bytes-like")
        payload = bytes(value)
        ttl = int(ttl_sec)

        client = self._redis
        if client is not None and self._backend == "redis":
            try:
                if ttl <= 0:
                    client.delete(key)
                else:
                    client.set(key, payload, ex=ttl)
                return
            except (redis.RedisError, OSError) as exc:
                self._demote_to_memory(exc)

        now = time.monotonic()
        with self._lock:
            if ttl <= 0:
                self._memory.pop(key, None)
                return
            self._prune_expired_locked(now)
            if key in self._memory:
                self._memory.move_to_end(key)
            else:
                while len(self._memory) >= self._max_entries:
                    self._memory.popitem(last=False)
            self._memory[key] = (payload, now + ttl)

    def get_json(self, key: str) -> Any | None:
        """Fetch and decode a JSON value for `key`, or return None on miss."""
        raw = self.get_bytes(key)
        if raw is None:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.warning("Corrupted JSON cache entry for key %s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_sec: int = DEFAULT_TTL_SEC) -> None:
        """Serialize `value` as UTF-8 JSON and store it under `key` with a TTL."""
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.set_bytes(key, encoded, ttl_sec=ttl_sec)

    def stats(self) -> dict[str, Any]:
        """Return cache backend health, hit rate, entry count, and credits saved."""
        entries = 0
        client = self._redis
        if client is not None and self._backend == "redis":
            try:
                entries = int(client.dbsize())
            except (redis.RedisError, OSError) as exc:
                self._demote_to_memory(exc)

        now = time.monotonic()
        with self._lock:
            backend = self._backend
            if backend == "memory":
                self._prune_expired_locked(now)
                entries = len(self._memory)
            hits = self._hits
            misses = self._misses
            total = hits + misses
            hit_rate = round(hits / total, 4) if total > 0 else 0.0
            saved = round(self._estimated_credits_saved, 4)

        return {
            "backend": backend,
            "hits": hits,
            "misses": misses,
            "hitRate": hit_rate,
            "entries": entries,
            "estimatedCreditsSaved": saved,
        }
