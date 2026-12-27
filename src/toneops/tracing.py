"""Optional Langfuse observability tracer for ToneOps evaluations and repairs.

Gracefully degrades to an in-memory counter / no-op when LANGFUSE_PUBLIC_KEY or
LANGFUSE_SECRET_KEY are unset, so local dev, tests, and CI never require cloud keys.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)


class ToneOpsTracer:
    """Thin, exception-safe wrapper around Langfuse trace logging."""

    def __init__(
        self,
        *,
        public_key: str | None = None,
        secret_key: str | None = None,
        host: str | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._events_recorded = 0
        self._last_trace_id: str | None = None
        self._client: Any = None
        self._backend = "noop"

        pk = public_key or os.getenv("LANGFUSE_PUBLIC_KEY")
        sk = secret_key or os.getenv("LANGFUSE_SECRET_KEY")
        base_url = host or os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com"

        if pk and sk:
            try:
                from langfuse import Langfuse  # type: ignore[import-not-found]

                self._client = Langfuse(public_key=pk, secret_key=sk, host=base_url)
                self._backend = "langfuse"
            except (ImportError, RuntimeError, ValueError, OSError) as exc:
                logger.warning("Langfuse unavailable; falling back to no-op tracer: %s", exc)
                self._client = None
                self._backend = "noop"

    @property
    def backend(self) -> str:
        return self._backend

    def record_eval(
        self,
        *,
        trace_id: str,
        case_id: str,
        model: str,
        language: str,
        verdict: str,
        trust_score: float,
        attribution: str,
        ttfa_ms: int | None = None,
        cost_credits: float = 0.0,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """Record a PRAMA-5L evaluation event. Never raises."""
        payload = {
            "caseId": case_id,
            "model": model,
            "language": language,
            "verdict": verdict,
            "trustScore": trust_score,
            "attribution": attribution,
            "ttfaMs": ttfa_ms,
            "costCredits": cost_credits,
            **(metadata or {}),
        }
        with self._lock:
            self._events_recorded += 1
            self._last_trace_id = trace_id

        if self._client is not None:
            try:
                self._client.trace(
                    id=trace_id,
                    name="toneops.prama5l.eval",
                    metadata=payload,
                    tags=[language, model, verdict, attribution],
                )
                return True
            except (RuntimeError, ValueError, OSError, TypeError) as exc:
                logger.warning("Langfuse trace write skipped: %s", exc)
                return False
        return True

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "backend": self._backend,
                "eventsRecorded": self._events_recorded,
                "lastTraceId": self._last_trace_id,
            }
