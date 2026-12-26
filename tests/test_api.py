"""Unit tests for the FastAPI backend skeleton using TestClient."""

from pathlib import Path
from tempfile import mkdtemp

from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.main import create_app


def _make_client(session_cap: float = 80.0) -> TestClient:
    cfg = Settings(
        _env_file=None,
        SARVAM_API_KEY="sk_mock_only",
        TONEOPS_SESSION_CREDIT_CAP=session_cap,
        TONEOPS_TOTAL_CREDIT_BUDGET=1000.0,
    )
    return TestClient(create_app(cfg, audio_root=Path(mkdtemp()) / "audio"))


def test_health_reports_configured_key_without_leaking_it() -> None:
    client = _make_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["sarvamKeyConfigured"] is True
    assert body["sessionCreditCap"] == 80.0
    assert body["sampleDataMode"] is False
    assert "sk_mock_only" not in resp.text


def test_credits_endpoint_returns_camel_case() -> None:
    client = _make_client(session_cap=50.0)
    resp = client.get("/v1/credits")
    assert resp.status_code == 200
    body = resp.json()
    assert body["sessionCap"] == 50.0
    assert body["sessionUsed"] == 0.0
    assert body["sessionRemaining"] == 50.0
    assert body["totalBudget"] == 1000.0


def test_create_and_fetch_run() -> None:
    client = _make_client()
    create_resp = client.post(
        "/v1/runs",
        json={
            "title": "Hindi banking smoke run",
            "packs": ["banking"],
            "models": ["bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 15.0,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    run_id = created["id"]
    assert created["status"] == "running"
    assert created["creditCap"] == 15.0

    list_resp = client.get("/v1/runs")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/v1/runs/{run_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["title"] == "Hindi banking smoke run"


def test_create_run_rejects_mismatched_speaker() -> None:
    client = _make_client()
    resp = client.post(
        "/v1/runs",
        json={
            "title": "Invalid speaker test",
            "packs": ["banking"],
            "models": ["bulbul:v4-flash"],
            "speaker": "meera",  # bulbul:v3 speaker, not v4-flash
            "creditCap": 10.0,
        },
    )
    assert resp.status_code == 422


def test_create_run_rejects_cap_above_session_cap() -> None:
    client = _make_client(session_cap=10.0)
    resp = client.post(
        "/v1/runs",
        json={
            "title": "Too expensive run",
            "packs": ["banking"],
            "models": ["bulbul:v4-flash"],
            "speaker": "ishita_hi_banking",
            "creditCap": 25.0,
        },
    )
    assert resp.status_code == 402
    body = resp.json()
    assert body["error"] == "credit_cap_exceeded"
    assert body["scope"] == "session"


def test_get_missing_run_returns_404() -> None:
    client = _make_client()
    resp = client.get("/v1/runs/does-not-exist")
    assert resp.status_code == 404


def test_scorecard_returns_honest_zero_metrics_before_live_runs() -> None:
    client = _make_client()
    resp = client.get("/v1/scorecard")
    assert resp.status_code == 200
    body = resp.json()
    assert body["isSampleData"] is True
    assert body["humanLabelledClips"] == 0
    assert body["modelRows"] == []
