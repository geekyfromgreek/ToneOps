"""Optional Langfuse observability tracer for ToneOps evaluations and repairs.

Supports the modern Langfuse OpenTelemetry SDK (v3+/v5, pinned `langfuse>=2.57.0`,
installed `5.3.0`) using `start_as_current_observation`, deterministic
`create_trace_id(seed=...)`, structured `create_score` metrics, `environment`,
and `release` tags. Falls back cleanly to a legacy `.trace()` client or an
in-memory no-op counter when LANGFUSE_PUBLIC_KEY or LANGFUSE_SECRET_KEY are unset.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)


def _verdict_level(verdict: str) -> str:
    low = verdict.strip().lower()
    if low == "block":
        return "ERROR"
    if low == "review":
        return "WARNING"
    return "DEFAULT"


class ToneOpsTracer:
    """Thin, exception-safe wrapper around Langfuse trace and score logging."""

    def __init__(
        self,
        *,
        public_key: str | None = None,
        secret_key: str | None = None,
        host: str | None = None,
        environment: str | None = None,
        release: str | None = None,
        client: Any = None,
    ) -> None:
        self._lock = threading.Lock()
        self._events_recorded = 0
        self._last_trace_id: str | None = None
        self._client: Any = None
        self._backend = "noop"
        self._base_url = host or os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com"

        if client is not None:
            self._client = client
            self._backend = "langfuse"
            return

        pk = public_key or os.getenv("LANGFUSE_PUBLIC_KEY")
        sk = secret_key or os.getenv("LANGFUSE_SECRET_KEY")
        env_name = environment or os.getenv("TONEOPS_ENV") or "production"
        rel = release or os.getenv("TONEOPS_RELEASE") or "v2.1"

        if pk and sk:
            try:
                from langfuse import Langfuse  # type: ignore[import-not-found]

                try:
                    self._client = Langfuse(
                        public_key=pk,
                        secret_key=sk,
                        base_url=self._base_url,
                        environment=env_name,
                        release=rel,
                    )
                except TypeError:
                    # Legacy v2 SDK fallback where `host=` was used instead of `base_url=`
                    self._client = Langfuse(public_key=pk, secret_key=sk, host=self._base_url)
                self._backend = "langfuse"
            except (ImportError, RuntimeError, ValueError, OSError, TypeError) as exc:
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
        """Record a PRAMA-5L evaluation observation and scores. Never raises."""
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

        if self._client is None:
            return True

        try:
            if hasattr(self._client, "start_as_current_observation"):
                # Modern Langfuse v3+/v5 OpenTelemetry API
                otel_trace_id = (
                    self._client.create_trace_id(seed=trace_id)
                    if hasattr(self._client, "create_trace_id")
                    else trace_id
                )
                level = _verdict_level(verdict)
                with self._client.start_as_current_observation(
                    trace_context={"trace_id": otel_trace_id},
                    name="toneops.prama5l.eval",
                    as_type="evaluator",
                    model=model,
                    input={"caseId": case_id, "language": language},
                    output={
                        "verdict": verdict,
                        "trustScore": trust_score,
                        "attribution": attribution,
                    },
                    metadata=payload,
                    level=level,
                    status_message=f"PRAMA-5L {verdict} ({attribution})",
                ):
                    pass

                if hasattr(self._client, "create_score"):
                    self._client.create_score(
                        name="prama5l_trust_score",
                        value=float(trust_score),
                        trace_id=otel_trace_id,
                        data_type="NUMERIC",
                        comment=f"case={case_id} model={model} lang={language}",
                    )
                    self._client.create_score(
                        name="prama5l_verdict",
                        value=verdict,
                        trace_id=otel_trace_id,
                        data_type="CATEGORICAL",
                        comment=f"attribution={attribution}",
                    )
                with self._lock:
                    self._last_trace_id = otel_trace_id
                return True

            if hasattr(self._client, "trace"):
                # Legacy Langfuse v2 API compatibility
                self._client.trace(
                    id=trace_id,
                    name="toneops.prama5l.eval",
                    metadata=payload,
                    tags=[language, model, verdict, attribution],
                )
                return True

            logger.warning("Langfuse client exposes neither v5 observation nor v2 trace API.")
            return False
        except (AttributeError, RuntimeError, ValueError, OSError, TypeError) as exc:
            logger.warning("Langfuse trace write skipped: %s", exc)
            return False

    def flush(self) -> None:
        """Flush buffered events to Langfuse Cloud if configured."""
        if self._client is not None and hasattr(self._client, "flush"):
            try:
                self._client.flush()
            except (AttributeError, RuntimeError, ValueError, OSError) as exc:
                logger.warning("Langfuse flush skipped: %s", exc)

    def shutdown(self) -> None:
        """Gracefully shut down the Langfuse client exporter."""
        if self._client is not None and hasattr(self._client, "shutdown"):
            try:
                self._client.shutdown()
            except (AttributeError, RuntimeError, ValueError, OSError) as exc:
                logger.warning("Langfuse shutdown skipped: %s", exc)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "backend": self._backend,
                "eventsRecorded": self._events_recorded,
                "lastTraceId": self._last_trace_id,
                "host": self._base_url if self._backend == "langfuse" else None,
            }
