"""Thread-safe credit breaker protecting session and per-run API budgets."""

from dataclasses import dataclass
from threading import Lock


class CreditCapExceededError(RuntimeError):
    """Raised before a paid API call when reserving credits would exceed a cap."""

    def __init__(
        self,
        message: str,
        *,
        scope: str,
        requested: float,
        used: float,
        cap: float,
    ) -> None:
        super().__init__(message)
        self.scope = scope
        self.requested = requested
        self.used = used
        self.cap = cap


@dataclass(frozen=True)
class CostEstimate:
    """Rough pre-call credit estimate (1 credit = INR 1)."""

    tts_credits: float
    stt_credits: float
    llm_credits: float

    @property
    def total(self) -> float:
        return round(self.tts_credits + self.stt_credits + self.llm_credits, 4)


def estimate_tts_credits(char_count: int, *, rate_per_1k_chars: float = 1.5) -> float:
    """Estimate TTS credits conservatively from input character count."""
    if char_count <= 0:
        return 0.0
    return round((char_count / 1000.0) * rate_per_1k_chars, 4)


def estimate_stt_credits(duration_sec: float, *, rate_per_minute: float = 0.5) -> float:
    """Estimate STT credits conservatively from audio duration in seconds."""
    if duration_sec <= 0.0:
        return 0.0
    return round((duration_sec / 60.0) * rate_per_minute, 4)


def estimate_llm_credits(total_tokens: int, *, rate_per_1k_tokens: float = 0.25) -> float:
    """Estimate LLM credits conservatively from total prompt + completion tokens."""
    if total_tokens <= 0:
        return 0.0
    return round((total_tokens / 1000.0) * rate_per_1k_tokens, 4)


def estimate_single_case_credits(
    char_count: int,
    *,
    expected_duration_sec: float = 6.0,
    stt_passes: int = 2,
    llm_tokens: int = 800,
) -> CostEstimate:
    """Estimate one TTS synthesis, verbatim+codemix STT, and one LLM judge/fix call."""
    return CostEstimate(
        tts_credits=estimate_tts_credits(char_count),
        stt_credits=round(estimate_stt_credits(expected_duration_sec) * max(stt_passes, 0), 4),
        llm_credits=estimate_llm_credits(llm_tokens),
    )


class CreditReservation:
    """Handle returned by CreditBreaker.reserve() to commit or release credits."""

    def __init__(self, breaker: "CreditBreaker", run_id: str | None, amount: float) -> None:
        self._breaker = breaker
        self._run_id = run_id
        self._reserved = round(amount, 4)
        self._settled = False

    def commit(self, actual_amount: float | None = None) -> None:
        """Finalize spend using actual_amount (or the originally reserved amount)."""
        if self._settled:
            return
        final_amount = self._reserved if actual_amount is None else round(actual_amount, 4)
        self._breaker._settle(self._run_id, self._reserved, final_amount)
        self._settled = True

    def release(self) -> None:
        """Cancel a reservation when a call fails before consuming credits."""
        if self._settled:
            return
        self._breaker._settle(self._run_id, self._reserved, 0.0)
        self._settled = True


class CreditBreaker:
    """Enforces both a global session cap and optional per-run caps.

    Callers should reserve an upper-bound estimate before invoking Sarvam, then
    commit actual usage or release on failure. All mutations hold a lock so
    concurrent FastAPI requests cannot race past the cap.
    """

    def __init__(self, session_cap: float = 80.0, total_budget: float = 1000.0) -> None:
        if session_cap < 0 or total_budget < 0:
            raise ValueError("Credit caps must be non-negative.")
        self._lock = Lock()
        self.session_cap = round(session_cap, 4)
        self.total_budget = round(total_budget, 4)
        self._session_used = 0.0
        self._run_caps: dict[str, float] = {}
        self._run_used: dict[str, float] = {}

    def register_run(self, run_id: str, run_cap: float) -> None:
        """Register or update a per-run credit ceiling."""
        if run_cap < 0:
            raise ValueError("Per-run credit cap must be non-negative.")
        with self._lock:
            self._run_caps[run_id] = round(run_cap, 4)
            self._run_used.setdefault(run_id, 0.0)

    def reserve(self, amount: float, *, run_id: str | None = None) -> CreditReservation:
        """Atomically reserve credits or raise CreditCapExceededError."""
        if amount < 0:
            raise ValueError("Credit amount must be non-negative.")
        req = round(amount, 4)
        with self._lock:
            if round(self._session_used + req, 4) > self.session_cap:
                raise CreditCapExceededError(
                    f"Session cap ({self.session_cap}) would be exceeded by reserving {req} "
                    f"(already used {self._session_used}).",
                    scope="session",
                    requested=req,
                    used=self._session_used,
                    cap=self.session_cap,
                )
            if run_id is not None and run_id in self._run_caps:
                used = self._run_used.get(run_id, 0.0)
                cap = self._run_caps[run_id]
                if round(used + req, 4) > cap:
                    raise CreditCapExceededError(
                        f"Run cap for {run_id} ({cap}) would be exceeded by reserving {req} "
                        f"(already used {used}).",
                        scope=f"run:{run_id}",
                        requested=req,
                        used=used,
                        cap=cap,
                    )
            self._session_used = round(self._session_used + req, 4)
            if run_id is not None:
                self._run_used[run_id] = round(self._run_used.get(run_id, 0.0) + req, 4)
            return CreditReservation(self, run_id, req)

    def _settle(self, run_id: str | None, reserved: float, actual: float) -> None:
        if actual < 0:
            raise ValueError("Actual credit amount must be non-negative.")
        delta = round(actual - reserved, 4)
        with self._lock:
            self._session_used = max(0.0, round(self._session_used + delta, 4))
            if run_id is not None:
                updated = max(0.0, round(self._run_used.get(run_id, 0.0) + delta, 4))
                self._run_used[run_id] = updated

    def snapshot(self) -> dict[str, object]:
        """Return a thread-safe view of current caps and usage."""
        with self._lock:
            remaining = max(0.0, round(self.session_cap - self._session_used, 4))
            return {
                "session_cap": self.session_cap,
                "session_used": self._session_used,
                "session_remaining": remaining,
                "total_budget": self.total_budget,
                "run_caps": dict(self._run_caps),
                "run_used": dict(self._run_used),
            }
