"""Redis cache proxy with automatic thread-safe in-memory LRU/TTL fallback.

Caches deterministic voice evaluation artifacts (synthesized TTS audio bytes,
STT transcript JSON payloads, and judge/evaluator outputs) keyed by canonical
SHA-256 hashes of their request parameters.

For TTS entries, keys normalize case, whitespace, harmless markdown wrappers,
and Indic digits (all 9 Unicode Indic decimal blocks) while embedding a strict
fact signature (numbers, dates, currency amounts, negations, and question marks)
so near-duplicate phrases with differing facts never collide. All lookups obey
a tight deadline (default 20 ms) where timeouts and errors degrade to a miss so
the cache can never slow live calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

import redis

from toneops.checkers import normalize_digits

logger = logging.getLogger(__name__)

DEFAULT_TTL_SEC = 86400
DEFAULT_MAX_ENTRIES = 512
DEFAULT_KEY_PREFIX = "toneops:v1"
DEFAULT_CREDIT_SAVING_PER_HIT = 0.15
DEFAULT_LOOKUP_DEADLINE_MS = 20.0
_MAX_CONSECUTIVE_TIMEOUTS_BEFORE_DEMOTE = 3

_DEFAULT_CREDIT_SAVINGS_BY_KIND: dict[str, float] = {
    "tts": 0.15,
    "stt": 0.05,
    "llm": 0.20,
}

# Markdown cleanup patterns that preserve inner text, emotion/sound tags (<happy>, [LAUGH]),
# negative numbers (-500), comparison operators (> 500), strikethrough (~~old~~),
# multiplication (2*3), and word-internal underscores (dict_id).
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(((?:https?://|mailto:|/|#)[^)]+)\)")
_MD_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_MD_BOLD_STAR_RE = re.compile(r"(?<!\w)\*\*([^\n]+?)\*\*(?!\w)")
_MD_ITALIC_STAR_RE = re.compile(r"(?<![\w\d])\*(?!\s)([^\n*]+?)(?<!\s)\*(?![\w\d])")
_MD_BOLD_UNDER_RE = re.compile(r"(?<!\w)__([^\n]+?)__(?!\w)")
_MD_ITALIC_UNDER_RE = re.compile(r"(?<!\w)_(?!\s)([^\n_]+?)(?<!\s)_(?!\w)")
_MD_HEADING_PREFIX_RE = re.compile(r"(?m)^\s{0,3}#{1,6}\s+")
_MD_BLOCKQUOTE_PREFIX_RE = re.compile(
    r"(?m)^[ \t]{0,3}>[ \t]+(?=[^\s\d₹$€£+\-\u2212.])"
)
_MD_BULLET_PREFIX_RE = re.compile(
    r"(?m)^[ \t]*[-*•][ \t]+(?=[^\s\d₹$€£+\-\u2212.])"
)
_WHITESPACE_RE = re.compile(r"\s+")

# Fact-safety extraction patterns (run after Indic digit normalization + casefold).
_APOSTROPHE_VARIANTS_RE = re.compile(r"[\u2018\u2019\u02bc]")
_FACT_NUMBER_RE = re.compile(
    r"(?<![\w])([+\-\u2212]?\d+(?:[.,:/\-\u2212]\d+)*(?:st|nd|rd|th)?)(?![\w])"
)
_FACT_DATE_RE = re.compile(
    r"(?<![\w/])(\d{1,4}[/-]\d{1,2}(?:[/-]\d{1,4})?)(?![\w/])"
)
_MONTH_TOKENS = (
    "jan",
    "january",
    "feb",
    "february",
    "mar",
    "march",
    "apr",
    "april",
    "may",
    "jun",
    "june",
    "jul",
    "july",
    "aug",
    "august",
    "sep",
    "sept",
    "september",
    "oct",
    "october",
    "nov",
    "november",
    "dec",
    "december",
    "जनवरी",
    "फ़रवरी",
    "फरवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
)
_INDIC_BOUNDARY_L = r"(?<![\w\u0900-\u0d7f])"
_INDIC_BOUNDARY_R = r"(?![\w\u0900-\u0d7f])"
_FACT_MONTH_RE = re.compile(
    _INDIC_BOUNDARY_L + "(" + "|".join(re.escape(m) for m in _MONTH_TOKENS) + ")" + _INDIC_BOUNDARY_R
)
_FACT_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr|usd|eur|gbp|\$|€|£|रुपये|रुपया|rupees?)\s*"
    r"([+-]?\d+(?:,\d{2,3})*(?:\.\d+)?)\s*(crores?|lakhs?|thousands?|cr|l|k)?(?![\w\u0900-\u0d7f])"
    r"|([+-]?\d+(?:,\d{2,3})*(?:\.\d+)?)\s*"
    r"(₹|rs\.?|inr|usd|eur|gbp|\$|€|£|रुपये|रुपया|rupees?|crores?|lakhs?|thousands?|cr|l|k)"
    + _INDIC_BOUNDARY_R
)
_FACT_CURRENCY_TOKEN_RE = re.compile(
    r"(?:₹|\$|€|£|"
    + _INDIC_BOUNDARY_L
    + r"(?:rs\.?|inr|usd|eur|gbp|rupees?|रुपये|रुपया|crores?|lakhs?|thousands?|हज़ार|हजार|लाख|करोड़)"
    + _INDIC_BOUNDARY_R
    + r")"
)
_NEGATION_TOKENS = (
    "not",
    "no",
    "non",
    "never",
    "none",
    "nothing",
    "neither",
    "nor",
    "without",
    "cannot",
    "can't",
    "won't",
    "don't",
    "doesn't",
    "didn't",
    "isn't",
    "aren't",
    "wasn't",
    "weren't",
    "hasn't",
    "haven't",
    "hadn't",
    "couldn't",
    "wouldn't",
    "shouldn't",
    "mustn't",
    "नहीं",
    "नही",
    "मत",
    "बिना",
    "ना",
    "न",
    "नाही",
    "नको",
    "নয়",
    "না",
    "নাই",
    "নি",
    "இல்லை",
    "காது",
    "కాదు",
    "లేదు",
    "ಇಲ್ಲ",
    "ಆಗಿಲ್ಲ",
    "അല്ല",
    "ഇല്ല",
    "ਨਹੀਂ",
    "નથી",
    "નહીં",
    "ના",
    "ନାହିଁ",
    "ନୁହେଁ",
)
_NEGATION_SUFFIX_RE = re.compile(
    r"(?:[\u0980-\u09ff]+(?:নি|নাই))"
    r"|(?:[\u0b00-\u0b7f]+(?:ନାହିଁ|ନୁହେଁ))"
    r"|(?:[\u0b80-\u0bff]+(?:வில்லை|இல்லை))"
    r"|(?:[\u0c00-\u0c7f]+(?:లేదు|కాదు))"
    r"|(?:[\u0c80-\u0cff]+(?:ಲಿಲ್ಲ|ವಿಲ್ಲ|ಗಿಲ್ಲ|ಿಲ್ಲ|ಇಲ್ಲ))"
    r"|(?:[\u0d00-\u0d7f]+(?:യില്ല|ില്ല|ഇല്ല|അല്ല))"
)
_FACT_NEGATION_RE = re.compile(
    _INDIC_BOUNDARY_L
    + "("
    + "|".join(re.escape(tok) for tok in _NEGATION_TOKENS)
    + ")"
    + _INDIC_BOUNDARY_R
)


def normalize_tts_text_for_cache(text: str) -> str:
    """Normalize case, whitespace, harmless markdown, and Indic digits for TTS cache keys.

    Strictly preserves numbers, signs, decimals, dates, currency symbols/amounts,
    negations, emotion/sound markup tags (<happy>, [LAUGH]), and question marks.
    """
    cleaned = unicodedata.normalize("NFC", str(text or ""))
    cleaned = normalize_digits(cleaned)
    cleaned = _MD_HEADING_PREFIX_RE.sub("", cleaned)
    cleaned = _MD_BLOCKQUOTE_PREFIX_RE.sub("", cleaned)
    cleaned = _MD_BULLET_PREFIX_RE.sub("", cleaned)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _MD_INLINE_CODE_RE.sub(r"\1", cleaned)
    cleaned = _MD_BOLD_STAR_RE.sub(r"\1", cleaned)
    cleaned = _MD_ITALIC_STAR_RE.sub(r"\1", cleaned)
    cleaned = _MD_BOLD_UNDER_RE.sub(r"\1", cleaned)
    cleaned = _MD_ITALIC_UNDER_RE.sub(r"\1", cleaned)
    cleaned = cleaned.casefold()
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def extract_fact_signature(text: str) -> dict[str, Any]:
    """Extract ordered fact tokens that must match exactly to allow TTS cache reuse.

    Captures numbers (including leading zeros, signs, decimals, ordinals, and digit
    separators), dates (numeric slash/dash dates and month names), currency
    amounts/units, negations (English with straight/curly apostrophes and major
    Indian scripts), and question marks ('?', '？', '؟').
    """
    norm = normalize_tts_text_for_cache(text)
    neg_norm = _APOSTROPHE_VARIANTS_RE.sub("'", norm)
    numbers = _FACT_NUMBER_RE.findall(norm)
    dates = _FACT_DATE_RE.findall(norm) + _FACT_MONTH_RE.findall(norm)
    raw_amounts: list[str] = []
    for match in _FACT_AMOUNT_RE.finditer(norm):
        raw_amounts.append(_WHITESPACE_RE.sub(" ", match.group(0)).strip())
    currency_tokens = _FACT_CURRENCY_TOKEN_RE.findall(norm)
    negations = _FACT_NEGATION_RE.findall(neg_norm) + _NEGATION_SUFFIX_RE.findall(neg_norm)
    question_marks = norm.count("?") + norm.count("？") + norm.count("؟")
    return {
        "numbers": numbers,
        "dates": dates,
        "amounts": raw_amounts,
        "currencies": currency_tokens,
        "negations": negations,
        "question_marks": question_marks,
    }


def are_cache_texts_fact_safe(text_a: str, text_b: str) -> bool:
    """Return True iff two utterances share an identical fact signature."""
    return extract_fact_signature(text_a) == extract_fact_signature(text_b)


def _run_with_deadline(
    fn: Callable[[], Any],
    deadline_sec: float,
) -> tuple[bool, bool, Any, BaseException | None]:
    """Execute `fn` on a daemon thread bounded by `deadline_sec`.

    Returns `(ok, timed_out, value, error)`. Using a daemon thread guarantees a
    stalled Redis socket cannot block request latency or process shutdown.
    """
    done = threading.Event()
    outcome: dict[str, Any] = {"value": None, "error": None}

    def _worker() -> None:
        try:
            outcome["value"] = fn()
        except BaseException as exc:  # noqa: BLE001 - degrade any lookup error to miss
            outcome["error"] = exc
        finally:
            done.set()

    thread = threading.Thread(target=_worker, name="toneops-cache-get", daemon=True)
    thread.start()
    if not done.wait(timeout=max(0.0001, deadline_sec)):
        return False, True, None, TimeoutError(f"Cache lookup exceeded {deadline_sec * 1000:.1f} ms")
    err = outcome["error"]
    if err is not None:
        return False, False, None, err
    return True, False, outcome["value"], None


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
    any field cannot collide with another field combination. Keeps clips
    separated by `(model, speaker, language, dict_id, speech_sample_rate,
    output_audio_codec)` so cached studio WAV bytes are never served for
    telephony (e.g. 8 kHz / mulaw) requests.

    For `kind="tts"`, normalizes case, whitespace, harmless markdown, and Indic
    digits while embedding the strict `facts` signature so near-duplicates that
    differ in any number, date, amount, negation, or `?` never collide.
    """
    kind_norm = str(kind or "generic").strip().lower() or "generic"
    raw_text = str(text or "")
    payload: dict[str, Any] = {
        "kind": kind_norm,
        "text": normalize_tts_text_for_cache(raw_text) if kind_norm == "tts" else raw_text,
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
    if kind_norm == "tts":
        payload["facts"] = extract_fact_signature(raw_text)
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
        lookup_deadline_ms: float = DEFAULT_LOOKUP_DEADLINE_MS,
        credit_per_hit: float = DEFAULT_CREDIT_SAVING_PER_HIT,
        credit_savings_by_kind: dict[str, float] | None = None,
    ) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be greater than 0")
        if lookup_deadline_ms <= 0:
            raise ValueError("lookup_deadline_ms must be greater than 0")
        self._max_entries = max_entries
        self._default_ttl_sec = default_ttl_sec
        self._lookup_deadline_ms = float(lookup_deadline_ms)
        self._credit_per_hit = max(0.0, float(credit_per_hit))
        self._credit_savings_by_kind = (
            dict(_DEFAULT_CREDIT_SAVINGS_BY_KIND)
            if credit_savings_by_kind is None
            else {k.strip().lower(): max(0.0, float(v)) for k, v in credit_savings_by_kind.items()}
        )

        self._lock = threading.Lock()
        self._stats_lock = threading.Lock()  # leaf lock: never acquire _lock while holding it
        self._memory: OrderedDict[str, tuple[bytes, float]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._deadline_timeouts = 0
        self._consecutive_timeouts = 0
        self._errors = 0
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

    @property
    def lookup_deadline_ms(self) -> float:
        """Return the configured cache lookup deadline in milliseconds."""
        return self._lookup_deadline_ms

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

    def _record_hit(self, key: str) -> None:
        with self._stats_lock:
            self._hits += 1
            self._estimated_credits_saved += self._credit_value_for_key(key)

    def _record_miss(self) -> None:
        with self._stats_lock:
            self._misses += 1

    def _record_timeout(self, *, count_consecutive: bool = False) -> bool:
        with self._stats_lock:
            self._deadline_timeouts += 1
            self._misses += 1
            if count_consecutive:
                self._consecutive_timeouts += 1
                return self._consecutive_timeouts >= _MAX_CONSECUTIVE_TIMEOUTS_BEFORE_DEMOTE
            return False

    def _record_error(self) -> None:
        with self._stats_lock:
            self._errors += 1
            self._consecutive_timeouts = 0
            self._misses += 1

    def _reset_consecutive_timeouts(self) -> None:
        with self._stats_lock:
            self._consecutive_timeouts = 0

    def get_bytes(self, key: str, *, deadline_ms: float | None = None) -> bytes | None:
        """Fetch raw bytes for `key`, or return None on miss, expiration, timeout, or error.

        Enforces a tight lookup deadline (defaults to `self.lookup_deadline_ms`, 20 ms)
        so cache latency or outages never slow live voice requests.
        """
        eff_ms = self._lookup_deadline_ms if deadline_ms is None else float(deadline_ms)
        if eff_ms <= 0:
            self._record_timeout()
            return None
        deadline_sec = eff_ms / 1000.0
        started = time.monotonic()

        if not self._lock.acquire(timeout=deadline_sec):
            self._record_timeout()
            logger.warning("Cache lock exceeded %.1f ms deadline for key %s", eff_ms, key)
            return None
        try:
            client = self._redis
            backend = self._backend
            if backend != "redis" or client is None:
                if (time.monotonic() - started) > deadline_sec:
                    self._record_timeout()
                    return None
                now = time.monotonic()
                entry = self._memory.get(key)
                if entry is None:
                    self._record_miss()
                    return None
                payload, expires_at = entry
                if expires_at <= now:
                    self._memory.pop(key, None)
                    self._record_miss()
                    return None
                self._memory.move_to_end(key)
                self._record_hit(key)
                return payload
        except Exception as exc:  # noqa: BLE001 - degrade lookup error to miss
            self._record_error()
            logger.warning("Memory cache lookup error for key %s: %s", key, exc)
            return None
        finally:
            self._lock.release()

        remaining_sec = deadline_sec - (time.monotonic() - started)
        if remaining_sec <= 0:
            self._record_timeout()
            logger.warning("Cache lookup exceeded %.1f ms deadline before Redis get", eff_ms)
            return None
        ok, timed_out, value, exc = _run_with_deadline(
            lambda: client.get(key),
            deadline_sec=remaining_sec,
        )
        if timed_out:
            should_demote = self._record_timeout(count_consecutive=True)
            logger.warning("Cache lookup timed out after %.1f ms for key %s", eff_ms, key)
            if should_demote and isinstance(exc, Exception):
                self._demote_to_memory(exc)
            return None
        if not ok:
            self._record_error()
            if isinstance(exc, (redis.RedisError, OSError)):
                self._demote_to_memory(exc)
            else:
                logger.warning("Cache lookup error for key %s: %s", key, exc)
            return None
        if (time.monotonic() - started) > deadline_sec:
            self._record_timeout(count_consecutive=True)
            logger.warning("Cache lookup exceeded %.1f ms deadline after Redis get", eff_ms)
            return None
        self._reset_consecutive_timeouts()
        if value is None:
            self._record_miss()
            return None
        self._record_hit(key)
        return bytes(value)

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

    def get_tts_audio(
        self,
        *,
        text: str,
        language: str,
        speaker: str,
        model: str,
        dict_id: str = "",
        speech_sample_rate: int | None = None,
        output_audio_codec: str | None = None,
        deadline_ms: float | None = None,
    ) -> bytes | None:
        """Lookup cached TTS audio using fact-safe key normalization and tight deadline."""
        key = make_cache_key(
            kind="tts",
            text=text,
            language=language,
            speaker=speaker,
            model=model,
            dict_id=dict_id,
            speech_sample_rate=speech_sample_rate,
            output_audio_codec=output_audio_codec,
        )
        return self.get_bytes(key, deadline_ms=deadline_ms)

    def set_tts_audio(
        self,
        *,
        text: str,
        language: str,
        speaker: str,
        model: str,
        audio_bytes: bytes,
        dict_id: str = "",
        speech_sample_rate: int | None = None,
        output_audio_codec: str | None = None,
        ttl_sec: int = DEFAULT_TTL_SEC,
    ) -> str:
        """Store TTS audio keyed by `(model, speaker, language, dict_id, sample_rate, codec)`."""
        key = make_cache_key(
            kind="tts",
            text=text,
            language=language,
            speaker=speaker,
            model=model,
            dict_id=dict_id,
            speech_sample_rate=speech_sample_rate,
            output_audio_codec=output_audio_codec,
        )
        self.set_bytes(key, audio_bytes, ttl_sec=ttl_sec)
        return key

    def get_json(self, key: str, *, deadline_ms: float | None = None) -> Any | None:
        """Fetch and decode a JSON value for `key`, or return None on miss/timeout/error."""
        raw = self.get_bytes(key, deadline_ms=deadline_ms)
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
        """Return cache backend health, hit rate, entry count, deadlines, and credits saved."""
        entries = 0
        with self._lock:
            client = self._redis
            backend = self._backend
        if client is not None and backend == "redis":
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
        with self._stats_lock:
            hits = self._hits
            misses = self._misses
            saved = round(self._estimated_credits_saved, 4)
            timeouts = self._deadline_timeouts
            errors = self._errors
        total = hits + misses
        hit_rate = round(hits / total, 4) if total > 0 else 0.0

        return {
            "backend": backend,
            "hits": hits,
            "misses": misses,
            "hitRate": hit_rate,
            "entries": entries,
            "estimatedCreditsSaved": saved,
            "lookupDeadlineMs": round(self._lookup_deadline_ms, 2),
            "deadlineTimeouts": timeouts,
            "errors": errors,
        }
