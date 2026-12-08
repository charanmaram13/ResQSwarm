"""Tests for Weather Intelligence, Guided 7-Stage Hackathon Demo, Decision Explanations, and What-If."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app
from app.models.schemas import (
    Coordinates,
    DisasterType,
    EmergencyReport,
    WeatherDataSource,
    WeatherRiskLevel,
)
from app.services.store import store
from app.services.weather_service import WeatherService

client = TestClient(app)


def setup_function():
    client.post("/api/demo/reset")


def test_weather_service_labels_simulated_and_escalates_on_multiplier():
    ws = WeatherService()
    report = EmergencyReport(
        id="REP-W1",
        disaster_type=DisasterType.FLOOD,
        location_name="Velachery Low-Lying Basin",
        coordinates=Coordinates(lat=12.9815, lng=80.2180),
        affected_population=5200,
        description="Severe flash flooding reported.",
        vulnerable_groups=["elderly"],
    )
    baseline = ws.assess_location_weather(report, rainfall_multiplier=1.0)
    assert baseline.data_source == WeatherDataSource.SIMULATED
    assert baseline.rainfall_mm_hr > 0
    assert baseline.risk_level in (WeatherRiskLevel.HIGH, WeatherRiskLevel.EXTREME)

    escalated = ws.assess_location_weather(report, rainfall_multiplier=1.65)
    assert escalated.data_source == WeatherDataSource.SIMULATED
    assert escalated.rainfall_mm_hr > baseline.rainfall_mm_hr
    assert escalated.risk_level == WeatherRiskLevel.EXTREME
    assert "WHAT-IF" in escalated.risk_reason


def test_guided_demo_stages_navigation_no_duplicate_execution_and_approval():
    # Start Demo at Stage 1 without auto-advance
    r1 = client.post("/api/demo/start?auto_advance=false")
    assert r1.status_code == 200
    s1 = r1.json()
    assert s1["active"] is True
    assert s1["current_stage"] == 1
    assert s1["stage_code"] == "DISASTER_DETECTED"

    # Step through stages 2..7
    expected_codes = [
        "WEATHER_INTELLIGENCE",
        "AI_AGENT_ACTIVATION",
        "RESOURCE_ALLOCATION",
        "ROUTE_OPTIMISATION",
        "RESPONSE_PLAN",
        "HUMAN_APPROVAL",
    ]
    for idx, code in enumerate(expected_codes, start=2):
        rn = client.post("/api/demo/next")
        assert rn.status_code == 200
        body = rn.json()
        assert body["current_stage"] == idx
        assert body["stage_code"] == code

    state_at_7 = client.get("/api/state").json()
    op_id = state_at_7["demo"]["operation_id"]
    assert op_id is not None
    assert len(state_at_7["reports"]) == 3
    assert state_at_7["weather"]["data_source"] == "simulated"
    assert len(state_at_7["decision_explanations"]) >= 4
    activity_count_at_7 = len(state_at_7["agent_activities"])

    # Step backwards & forwards: must pause and NOT duplicate agent execution
    rp = client.post("/api/demo/prev")
    assert rp.status_code == 200
    assert rp.json()["current_stage"] == 6
    assert rp.json()["paused"] is True

    rf = client.post("/api/demo/next")
    assert rf.status_code == 200
    assert rf.json()["current_stage"] == 7
    assert len(client.get("/api/agents/activity?limit=200").json()) == activity_count_at_7

    # Pause & Resume controls work cleanly
    assert client.post("/api/demo/pause").json()["paused"] is True
    assert client.post("/api/demo/resume").json()["paused"] is False

    # Approve plan (without background sleep) and advance deliveries to completion
    app_resp = client.post(
        f"/api/operations/{op_id}/approve?simulate_delivery=false",
        json={"operator_name": "Hackathon Judge", "notes": "Approved Stage 7"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "dispatched"

    client.post(f"/api/operations/{op_id}/advance-delivery")
    final_op = client.post(f"/api/operations/{op_id}/advance-delivery").json()
    assert final_op["status"] == "completed"

    impact = client.get("/api/impact").json()
    assert impact["total_affected_locations"] == 3
    assert impact["deliveries_completed"] == impact["total_deliveries"]
    assert impact["resources_allocated"] > 0
    assert impact["is_simulated"] is True


def test_what_if_flood_worsens_reassesses_priorities_and_routes():
    # Launch demo to stage 6 first
    client.post("/api/demo/start?auto_advance=false")
    for _ in range(5):
        client.post("/api/demo/next")

    before_state = client.get("/api/state").json()
    before_rain = max(w["rainfall_mm_hr"] for w in before_state["weather"]["assessments"])

    wif_resp = client.post("/api/demo/what-if")
    assert wif_resp.status_code == 200
    wif = wif_resp.json()
    assert wif["rainfall_multiplier"] == 1.65
    assert wif["is_simulated"] is True
    assert len(wif["changes"]) == 4

    after_state = client.get("/api/state").json()
    after_rain = max(w["rainfall_mm_hr"] for w in after_state["weather"]["assessments"])
    assert after_rain > before_rain
    assert after_state["weather"]["data_source"] == "simulated"
    assert len(after_state["road_blockages"]) >= 2
    assert after_state["operations"][-1]["status"] == "awaiting_approval"

    # Reset cleanly clears everything back to idle
    rst = client.post("/api/demo/reset").json()
    assert rst["active"] is False
    assert rst["current_stage"] == 0
    assert len(store.reports) == 0


def test_hospitals_shelters_six_agents_and_custom_simulation_end_to_end():
    assert len(client.get("/api/hospitals").json()) >= 3
    assert len(client.get("/api/shelters").json()) >= 3

    agents_before = client.get("/api/agents/summary").json()
    assert len(agents_before) == 6
    assert [a["name"] for a in agents_before] == [
        "Disaster Detection Agent",
        "Incident Assessment Agent",
        "Resource Allocation Agent",
        "Logistics Planning Agent",
        "Route Optimisation Agent",
        "Coordination Agent",
    ]

    # Run custom Simulation Centre scenario (earthquake, critical severity, auto_dispatch=True)
    sim_resp = client.post(
        "/api/simulation/custom/start?fast_mode=true",
        json={
            "disaster_type": "earthquake",
            "location_name": "Adyar Estuary Ward",
            "coordinates": {"lat": 13.0012, "lng": 80.2565},
            "severity": "critical",
            "affected_population": 3800,
            "simulate_road_blockage": True,
            "auto_dispatch": True,
        },
    )
    assert sim_resp.status_code == 200
    plan = sim_resp.json()
    assert plan["status"] == "completed"
    assert plan["intelligence"]["assessments"][0]["severity"] == "critical"

    state = client.get("/api/state").json()
    assert len(state["simulation_timeline"]) == 8
    assert all(step["status"] == "completed" for step in state["simulation_timeline"])
    assert state["agent_summaries"][0]["resources_handled"] >= 1


def test_settings_endpoint_never_exposes_secrets():
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    body = resp.json()
    assert "gemini_api_key" not in body
    assert "google_maps_server_api_key" not in body
    assert "operator_api_secret" not in body
    assert body["ortools_active"] is True

    upd = client.post("/api/settings", json={"demo_mode": True})
    assert upd.status_code == 200
    assert upd.json()["demo_mode"] is True


def test_simulation_repeatable_across_infrastructure_and_flood_manual_approval():
    # Run 1: Infrastructure collapse with auto_dispatch=False (manual human approval)
    infra_resp = client.post(
        "/api/simulation/custom/start?fast_mode=true",
        json={
            "disaster_type": "infrastructure_collapse",
            "location_name": "North Harbour Industrial Ward",
            "coordinates": {"lat": 13.128, "lng": 80.278},
            "severity": "high",
            "affected_population": 1900,
            "simulate_road_blockage": True,
            "auto_dispatch": False,
        },
    )
    assert infra_resp.status_code == 200
    op1 = infra_resp.json()
    assert op1["status"] == "awaiting_approval"

    # Manual approval & advance delivery updates timeline cleanly through Resolution
    op_id = op1["operation_id"]
    ap = client.post(
        f"/api/operations/{op_id}/approve?simulate_delivery=false",
        json={"operator_name": "Audit Supervisor", "notes": "Verified"},
    )
    assert ap.status_code == 200
    client.post(f"/api/operations/{op_id}/advance-delivery")
    final = client.post(f"/api/operations/{op_id}/advance-delivery").json()
    assert final["status"] == "completed"
    tl = client.get("/api/state").json()["simulation_timeline"]
    assert all(step["status"] == "completed" for step in tl)

    # Run 2: Immediate Flood re-run must reset cleanly without state corruption
    flood_resp = client.post(
        "/api/simulation/custom/start?fast_mode=true",
        json={
            "disaster_type": "flood",
            "location_name": "Velachery Low-Lying Basin",
            "coordinates": {"lat": 12.9815, "lng": 80.218},
            "severity": "critical",
            "affected_population": 3200,
            "simulate_road_blockage": True,
            "auto_dispatch": True,
        },
    )
    assert flood_resp.status_code == 200
    state2 = client.get("/api/state").json()
    assert len(state2["reports"]) == 1
    assert state2["reports"][0]["disaster_type"] == "flood"
    assert state2["operations"][-1]["status"] == "completed"
