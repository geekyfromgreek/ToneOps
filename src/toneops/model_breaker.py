"""Thread-safe per-(provider, model) circuit breaker for voice routing.

Implements the standard closed -> open -> half_open probe state machine,
tracking consecutive failures and timeout spikes independently per
`(provider, model)` key so degraded models trip cleanly into Level 1 /
Level 2 fallback routes without cascading latency across calls.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

BreakerState = Literal["closed", "open", "half_open"]

DEFAULT_FAILURE_THRESHOLD = 3
DEFAULT_RECOVERY_TIMEOUT_SEC = 30.0
DEFAULT_HALF_OPEN_MAX_PROBES = 1
DEFAULT_HALF_OPEN_SUCCESS_THRESHOLD = 1
DEFAULT_SLOW_LATENCY_MS = 2500


@dataclass
class _ModelHealth:
    state: BreakerState = "closed"
    consecutive_failures: int = 0
    timeout_spikes: int = 0
    total_successes: int = 0
    total_failures: int = 0
    half_open_successes: int = 0
    in_flight_probes: int = 0
    opened_at: float | None = None
    last_failure_at: float | None = None
    last_error_reason: str | None = None


class ModelCircuitBreaker:
    """Tracks health and gates traffic per `(provider, model)` pair.

    State transitions:
      - `closed` -> `open`: after `failure_threshold` consecutive failures
        or timeout spikes (`latency_ms >= slow_latency_ms`).
      - `open` -> `half_open`: once `recovery_timeout_sec` has elapsed, allowing
        up to `half_open_max_probes` probe request(s).
      - `half_open` -> `closed`: after `half_open_success_threshold` clean
        probe success(es).
      - `half_open` -> `open`: immediately on any probe failure or timeout spike.
    """

    def __init__(
        self,
        *,
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        recovery_timeout_sec: float = DEFAULT_RECOVERY_TIMEOUT_SEC,
        half_open_max_probes: int = DEFAULT_HALF_OPEN_MAX_PROBES,
        half_open_success_threshold: int = DEFAULT_HALF_OPEN_SUCCESS_THRESHOLD,
        slow_latency_ms: int = DEFAULT_SLOW_LATENCY_MS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold <= 0:
            raise ValueError("failure_threshold must be greater than 0")
        if recovery_timeout_sec < 0:
            raise ValueError("recovery_timeout_sec must be non-negative")
        if half_open_max_probes <= 0:
            raise ValueError("half_open_max_probes must be greater than 0")
        if half_open_success_threshold <= 0:
            raise ValueError("half_open_success_threshold must be greater than 0")
        if slow_latency_ms <= 0:
            raise ValueError("slow_latency_ms must be greater than 0")

        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = float(recovery_timeout_sec)
        self.half_open_max_probes = half_open_max_probes
        self.half_open_success_threshold = half_open_success_threshold
        self.slow_latency_ms = slow_latency_ms
        self._clock = clock
        self._lock = threading.Lock()
        self._models: dict[tuple[str, str], _ModelHealth] = {}

    @staticmethod
    def _normalize_key(provider: str, model: str) -> tuple[str, str]:
        p = str(provider or "").strip().lower()
        m = str(model or "").strip()
        if not p or not m:
            raise ValueError("provider and model must be non-empty strings")
        return (p, m)

    def _get_locked(self, key: tuple[str, str]) -> _ModelHealth:
        entry = self._models.get(key)
        if entry is None:
            entry = _ModelHealth()
            self._models[key] = entry
        return entry

    def _maybe_promote_half_open_locked(self, entry: _ModelHealth, now: float) -> None:
        if (
            entry.state == "open"
            and entry.opened_at is not None
            and (now - entry.opened_at) >= self.recovery_timeout_sec
        ):
            entry.state = "half_open"
            entry.half_open_successes = 0
            entry.in_flight_probes = 0

    def state(self, provider: str, model: str) -> BreakerState:
        """Return the current state for `(provider, model)` without consuming a probe slot."""
        key = self._normalize_key(provider, model)
        now = self._clock()
        with self._lock:
            entry = self._get_locked(key)
            self._maybe_promote_half_open_locked(entry, now)
            return entry.state

    def allow_request(self, provider: str, model: str) -> bool:
        """Return True if traffic (or a half-open probe) is allowed for `(provider, model)`."""
        key = self._normalize_key(provider, model)
        now = self._clock()
        with self._lock:
            entry = self._get_locked(key)
            self._maybe_promote_half_open_locked(entry, now)
            if entry.state == "closed":
                return True
            if entry.state == "half_open":
                if entry.in_flight_probes < self.half_open_max_probes:
                    entry.in_flight_probes += 1
                    return True
                return False
            return False

    def record_success(
        self,
        provider: str,
        model: str,
        *,
        latency_ms: int | None = None,
    ) -> BreakerState:
        """Record a call outcome, treating `latency_ms >= slow_latency_ms` as a timeout spike."""
        if latency_ms is not None and latency_ms >= self.slow_latency_ms:
            return self.record_failure(provider, model, reason="timeout_spike")

        key = self._normalize_key(provider, model)
        now = self._clock()
        with self._lock:
            entry = self._get_locked(key)
            self._maybe_promote_half_open_locked(entry, now)
            entry.total_successes += 1
            if entry.state == "closed":
                entry.consecutive_failures = 0
                return "closed"
            if entry.state == "half_open":
                entry.in_flight_probes = max(0, entry.in_flight_probes - 1)
                entry.half_open_successes += 1
                if entry.half_open_successes >= self.half_open_success_threshold:
                    entry.state = "closed"
                    entry.consecutive_failures = 0
                    entry.half_open_successes = 0
                    entry.opened_at = None
                    entry.last_error_reason = None
                return entry.state
            return entry.state

    def record_failure(
        self,
        provider: str,
        model: str,
        *,
        reason: str = "error",
    ) -> BreakerState:
        """Record a failure or timeout spike and trip/re-open the breaker when warranted."""
        key = self._normalize_key(provider, model)
        now = self._clock()
        reason_norm = str(reason or "error").strip().lower() or "error"
        with self._lock:
            entry = self._get_locked(key)
            self._maybe_promote_half_open_locked(entry, now)
            entry.total_failures += 1
            entry.consecutive_failures += 1
            entry.last_failure_at = now
            entry.last_error_reason = reason_norm
            if reason_norm in {"timeout", "timeout_spike"}:
                entry.timeout_spikes += 1

            should_open = entry.state == "half_open" or (
                entry.state == "closed" and entry.consecutive_failures >= self.failure_threshold
            )
            if should_open:
                entry.state = "open"
                entry.opened_at = now
                entry.half_open_successes = 0
                entry.in_flight_probes = 0
            return entry.state

    def select_candidate(
        self,
        candidates: list[tuple[str, str]],
    ) -> tuple[str, str] | None:
        """Return the first `(provider, model)` candidate permitted by its breaker."""
        for provider, model in candidates:
            if self.allow_request(provider, model):
                return (provider, model)
        return None

    def reset(self, provider: str | None = None, model: str | None = None) -> None:
        """Reset one `(provider, model)` entry, or all entries when omitted."""
        with self._lock:
            if provider is None and model is None:
                self._models.clear()
                return
            if provider is None or model is None:
                raise ValueError("Specify both provider and model, or neither.")
            key = self._normalize_key(provider, model)
            self._models.pop(key, None)

    def snapshot(self) -> dict[str, dict[str, Any]]:
        """Return a thread-safe snapshot keyed by `provider/model`."""
        now = self._clock()
        with self._lock:
            out: dict[str, dict[str, Any]] = {}
            for (provider, model), entry in sorted(self._models.items()):
                self._maybe_promote_half_open_locked(entry, now)
                out[f"{provider}/{model}"] = {
                    "provider": provider,
                    "model": model,
                    "state": entry.state,
                    "consecutiveFailures": entry.consecutive_failures,
                    "timeoutSpikes": entry.timeout_spikes,
                    "totalSuccesses": entry.total_successes,
                    "totalFailures": entry.total_failures,
                    "inFlightProbes": entry.in_flight_probes,
                    "lastReason": entry.last_error_reason,
                }
            return out
