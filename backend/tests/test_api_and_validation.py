"""API integration tests, input validation, sanitization, and edge-case tests."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app
from app.services.store import store

client = TestClient(app)


def setup_function():
    store.reset_for_simulation()


def test_health_endpoint_returns_service_adapters():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["services"]["ortools"] == "active"


def test_invalid_report_inputs_rejected_by_pydantic():
    # Invalid coordinates (lat > 90) and negative population
    bad_payload = {
        "disaster_type": "flood",
        "location_name": "X",  # too short (< 2)
        "coordinates": {"lat": 120.0, "lng": 80.2},
        "affected_population": 0,
        "description": "short",
    }
    resp = client.post("/api/reports", json=bad_payload)
    assert resp.status_code == 422


def test_report_sanitization_and_rejection_workflow():
    payload = {
        "disaster_type": "flood",
        "location_name": "<script>alert(1)</script>Adyar Ward",
        "coordinates": {"lat": 13.0012, "lng": 80.2565},
        "affected_population": 1400,
        "description": "Flooding reported near sub-station with stranded residents.",
        "vulnerable_groups": ["elderly"],
        "reported_by": "Dispatcher",
        "is_simulated": True,
    }
    resp = client.post("/api/reports?auto_orchestrate=true", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert "<" not in data["report"]["location_name"]
    op_id = data["operation"]["operation_id"]
    assert data["operation"]["status"] == "awaiting_approval"

    # Reject plan and verify cannot approve afterwards
    rej = client.post(
        f"/api/operations/{op_id}/reject",
        json={"operator_name": "Supervisor", "notes": "Route unsafe"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    app_resp = client.post(
        f"/api/operations/{op_id}/approve",
        json={"operator_name": "Supervisor", "notes": "Try again"},
    )
    assert app_resp.status_code == 400


def test_orchestrate_without_reports_returns_400():
    resp = client.post("/api/orchestrate")
    assert resp.status_code == 400
    assert "No active emergency reports" in resp.json()["detail"]


def test_approve_nonexistent_operation_returns_404():
    resp = client.post(
        "/api/operations/OP-DOES-NOT-EXIST/approve",
        json={"operator_name": "Supervisor", "notes": ""},
    )
    assert resp.status_code == 404


def test_websocket_receives_initial_snapshot_and_ping():
    with client.websocket_connect("/api/ws") as ws:
        initial = ws.receive_json()
        assert initial["type"] == "initial_state"
        assert "summary" in initial["payload"]
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"


def test_require_auth_blocks_unauthenticated_dispatch(monkeypatch):
    from app.config import get_settings
    from app.services.firebase_service import firebase_service

    monkeypatch.setattr(firebase_service.settings, "require_auth", True)
    try:
        resp = client.post(
            "/api/operations/OP-TEST/approve",
            json={"operator_name": "Supervisor", "notes": ""},
        )
        assert resp.status_code == 401
    finally:
        monkeypatch.setattr(firebase_service.settings, "require_auth", get_settings().require_auth)


def test_cors_allows_vercel_and_localhost_origins_and_blocks_unknown():
    allowed_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://frontend-seven-rho-cpok8fek2i.vercel.app",
        "https://resqswarm-preview-abc.vercel.app",
    ]
    for origin in allowed_origins:
        preflight = client.options(
            "/api/state",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == origin

        health = client.get("/api/health", headers={"Origin": origin})
        assert health.status_code == 200
        assert health.headers.get("access-control-allow-origin") == origin

    disallowed = client.options(
        "/api/state",
        headers={
            "Origin": "https://untrusted.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert disallowed.status_code == 400
    assert disallowed.headers.get("access-control-allow-origin") is None

