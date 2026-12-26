"""Offline tests for cumulative day-by-day credit caps and Sarvam ecosystem catalog."""

from datetime import date

from fastapi.testclient import TestClient

from toneops.config import Settings, compute_hackathon_day
from toneops.main import create_app


def test_compute_hackathon_day_and_cumulative_cap() -> None:
    assert compute_hackathon_day("2026-12-25", today=date(2026, 12, 25)) == 1
    assert compute_hackathon_day("2026-12-25", today=date(2026, 12, 26)) == 2
    assert compute_hackathon_day("2026-12-25", today=date(2026, 12, 29)) == 5
    # Clamps pre-start dates to Day 1
    assert compute_hackathon_day("2026-12-25", today=date(2026, 12, 20)) == 1

    cfg = Settings(
        _env_file=None,
        TONEOPS_HACKATHON_START_DATE="2026-12-25",
        TONEOPS_DAILY_CREDIT_CAP=80.0,
        TONEOPS_TOTAL_CREDIT_BUDGET=1000.0,
    )
    assert cfg.effective_session_credit_cap(today=date(2026, 12, 25)) == 80.0
    assert cfg.effective_session_credit_cap(today=date(2026, 12, 26)) == 160.0
    assert cfg.effective_session_credit_cap(today=date(2026, 12, 27)) == 240.0
    assert cfg.effective_session_credit_cap(today=date(2026, 12, 29)) == 400.0

    override_cfg = Settings(
        _env_file=None,
        TONEOPS_SESSION_CREDIT_CAP=50.0,
        TONEOPS_TOTAL_CREDIT_BUDGET=1000.0,
    )
    assert override_cfg.effective_session_credit_cap(today=date(2026, 12, 29)) == 50.0


def test_ecosystem_endpoint_lists_all_11_products() -> None:
    app = create_app(Settings(_env_file=None))
    client = TestClient(app)

    resp = client.get("/v1/ecosystem")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 11
    ids = {item["id"] for item in items}
    assert {
        "bulbul",
        "saaras",
        "sarvam_105b",
        "mayura_translate",
        "dictate",
        "document_ai",
        "voice_agents",
        "token_factory",
        "sarvam_prism",
        "content_studio",
        "cowork",
    } == ids

    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["hackathonDay"] >= 1
    assert body["dailyCreditCap"] == 80.0
    assert body["sessionCreditCap"] >= 80.0


def test_extended_sarvam_sdk_routes_registered() -> None:
    app = create_app(Settings(_env_file=None))
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/v1/tools/doc-ai/parse",
        "/v1/tools/doc-translate/jobs",
        "/v1/tools/dubbing/jobs",
        "/v1/tools/voice-cloning/voices",
        "/v1/tools/voice-cloning/watermark",
        "/v1/tools/decisions/evaluate",
    }
    assert expected.issubset(paths)

    client = TestClient(app)
    assert client.post("/v1/tools/decisions/evaluate", json={"state": {}}).status_code == 422
