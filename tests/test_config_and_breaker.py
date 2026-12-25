"""Unit tests for Settings and CreditBreaker (no live API calls)."""

import pytest

from toneops.config import Settings
from toneops.credit_breaker import (
    CreditBreaker,
    CreditCapExceededError,
    estimate_llm_credits,
    estimate_single_case_credits,
    estimate_stt_credits,
    estimate_tts_credits,
)


def test_settings_masks_api_key_in_repr() -> None:
    cfg = Settings(
        _env_file=None,
        SARVAM_API_KEY="sk_fake_test_secret_123",
        TONEOPS_SESSION_CREDIT_CAP=80.0,
    )
    assert cfg.has_sarvam_key() is True
    assert "sk_fake_test_secret_123" not in repr(cfg)
    assert cfg.get_sarvam_key() == "sk_fake_test_secret_123"


def test_settings_missing_key_raises() -> None:
    cfg = Settings(_env_file=None, SARVAM_API_KEY=None)
    assert cfg.has_sarvam_key() is False
    with pytest.raises(ValueError, match="SARVAM_API_KEY"):
        cfg.get_sarvam_key()


def test_credit_estimates_are_positive_and_bounded() -> None:
    assert estimate_tts_credits(0) == 0.0
    assert estimate_stt_credits(0.0) == 0.0
    assert estimate_llm_credits(0) == 0.0

    case_est = estimate_single_case_credits(
        char_count=120,
        expected_duration_sec=6.0,
        stt_passes=2,
        llm_tokens=800,
    )
    assert case_est.tts_credits == 0.18
    assert case_est.stt_credits == 0.1
    assert case_est.llm_credits == 0.2
    assert case_est.total == 0.48


def test_breaker_enforces_session_cap() -> None:
    cb = CreditBreaker(session_cap=5.0, total_budget=100.0)
    r1 = cb.reserve(3.5)
    r1.commit()
    assert cb.snapshot()["session_used"] == 3.5

    with pytest.raises(CreditCapExceededError) as exc_info:
        cb.reserve(2.0)
    assert exc_info.value.scope == "session"
    assert cb.snapshot()["session_used"] == 3.5


def test_breaker_enforces_per_run_cap() -> None:
    cb = CreditBreaker(session_cap=80.0, total_budget=1000.0)
    cb.register_run("run-1", 10.0)
    cb.register_run("run-2", 5.0)

    r1 = cb.reserve(8.0, run_id="run-1")
    r1.commit(6.0)
    assert cb.snapshot()["run_used"]["run-1"] == 6.0
    assert cb.snapshot()["session_used"] == 6.0

    with pytest.raises(CreditCapExceededError) as exc_info:
        cb.reserve(5.0, run_id="run-1")
    assert exc_info.value.scope == "run:run-1"

    # run-2 is unaffected by run-1's ceiling
    r2 = cb.reserve(4.0, run_id="run-2")
    r2.release()
    assert cb.snapshot()["run_used"]["run-2"] == 0.0
    assert cb.snapshot()["session_used"] == 6.0


def test_reservation_commit_and_release_are_idempotent() -> None:
    cb = CreditBreaker(session_cap=20.0, total_budget=100.0)
    res = cb.reserve(10.0)
    res.commit(4.0)
    res.commit(9.0)
    res.release()
    assert cb.snapshot()["session_used"] == 4.0
