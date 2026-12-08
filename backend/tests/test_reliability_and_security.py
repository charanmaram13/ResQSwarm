"""Reliability, concurrency, security, agent fallback, and optimizer edge-case tests."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.command_orchestrator import CommandOrchestratorAgent
from app.config import Settings
from app.main import app
from app.models.schemas import (
    Coordinates,
    DisasterIntelligenceItem,
    DisasterIntelligenceOutput,
    DisasterType,
    EmergencyReport,
    OperationStatus,
    ResourceAllocation,
    ResourceType,
    RoadBlockage,
    SeverityLevel,
    Vehicle,
    VehicleAssignment,
    VehicleStatus,
    VehicleType,
    Warehouse,
)
from app.optimization.allocator import allocate_resources
from app.optimization.vrp_solver import solve_relief_routes
from app.services.firebase_service import FirebaseService, firebase_service
from app.services.gemini_service import GeminiService
from app.services.maps_service import MapsService
from app.services.store import OperationalStore, store
from app.services.weather_service import WeatherService
from app.services.ws_manager import WebSocketManager

client = TestClient(app)


def setup_function():
    store.reset_for_simulation()


def _make_orchestrator():
    s = OperationalStore()
    ws = WebSocketManager()
    orch = CommandOrchestratorAgent(s, ws, GeminiService(), MapsService(), FirebaseService())
    return s, orch


@pytest.mark.asyncio
async def test_concurrent_approve_prevents_double_deduction_and_vehicle_hijack():
    s, orch = _make_orchestrator()
    rep = EmergencyReport(
        id="REP-CONC-1",
        disaster_type=DisasterType.FLOOD,
        location_name="Velachery Basin",
        coordinates=Coordinates(lat=12.9815, lng=80.2180),
        affected_population=2000,
        description="Severe flooding requiring immediate relief convoy.",
    )
    s.reports[rep.id] = rep
    plan = await orch.orchestrate_response([rep], title="Concurrent Approval Test")

    before_wh = s.snapshot_inventory()
    results = await asyncio.gather(
        orch.approve_and_dispatch(plan.operation_id, "Op-1", "First"),
        orch.approve_and_dispatch(plan.operation_id, "Op-2", "Second"),
        return_exceptions=True,
    )

    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], ValueError)

    # Stock must be deducted exactly once
    for alloc in plan.resource_plan.allocations:
        wh = s.warehouses[alloc.warehouse_id]
        for rt, qty in alloc.allocated.items():
            assert wh.inventory[rt] == before_wh[alloc.warehouse_id][rt] - qty


@pytest.mark.asyncio
async def test_overlapping_plans_cannot_over_allocate_stock_or_hijack_vehicle():
    s, orch = _make_orchestrator()
    rep1 = EmergencyReport(
        id="REP-OV-1",
        disaster_type=DisasterType.FLOOD,
        location_name="Velachery Zone 1",
        coordinates=Coordinates(lat=12.9815, lng=80.2180),
        affected_population=5500,
        description="Severe critical flash flood submerging main hospital access.",
        severity=SeverityLevel.CRITICAL,
    )
    rep2 = EmergencyReport(
        id="REP-OV-2",
        disaster_type=DisasterType.FLOOD,
        location_name="Velachery Zone 2",
        coordinates=Coordinates(lat=12.9820, lng=80.2190),
        affected_population=5500,
        description="Severe critical flash flood trapping elderly residents.",
        severity=SeverityLevel.CRITICAL,
    )
    s.reports[rep1.id] = rep1
    s.reports[rep2.id] = rep2

    plan1 = await orch.orchestrate_response([rep1], title="Plan 1")
    plan2 = await orch.orchestrate_response([rep2], title="Plan 2")

    await orch.approve_and_dispatch(plan1.operation_id, "Supervisor", "Go 1")

    # Second plan targets same nearest warehouse/vehicle which are now depleted/en_route
    with pytest.raises(ValueError):
        await orch.approve_and_dispatch(plan2.operation_id, "Supervisor", "Go 2")

    # Ensure zero negative inventory anywhere
    for wh in s.warehouses.values():
        assert all(qty >= 0 for qty in wh.inventory.values())


@pytest.mark.asyncio
async def test_reject_dispatched_operation_is_blocked_and_reroute_preserves_progress():
    s, orch = _make_orchestrator()
    rep = EmergencyReport(
        id="REP-REJ-1",
        disaster_type=DisasterType.EARTHQUAKE,
        location_name="Adyar Sector",
        coordinates=Coordinates(lat=13.0012, lng=80.2565),
        affected_population=1500,
        description="Earthquake structural damage reported near bridge.",
    )
    s.reports[rep.id] = rep
    plan = await orch.orchestrate_response([rep])
    await orch.approve_and_dispatch(plan.operation_id, "Supervisor", "Approved")

    with pytest.raises(ValueError):
        await orch.reject_plan(plan.operation_id, "Supervisor", "Too late")

    await orch.monitoring_agent.advance_delivery_tick(plan, increment_pct=40.0)
    assert plan.delivery_schedule[0].progress_pct == 40.0

    # Dynamic blockage reroute must preserve in-transit progress & DISPATCHED/IN_PROGRESS status
    blk = RoadBlockage(
        id="BLK-MID",
        name="Adyar Crossing",
        from_node="wh-central",
        to_node=rep.id,
        coordinates=Coordinates(lat=13.004, lng=80.24),
        reason="Debris obstruction",
        active=True,
    )
    updated = await orch.handle_road_blockage_and_recalculate(blk, operation_id=plan.operation_id)
    assert updated is not None
    assert updated.status == OperationStatus.IN_PROGRESS
    assert updated.delivery_schedule[0].progress_pct == 40.0


@pytest.mark.asyncio
async def test_gemini_demo_mode_guard_and_empty_assessment_recovery():
    # Even if a fake client & key are present, demo_mode=True must prevent live calls
    gs = GeminiService(Settings(demo_mode=True, gemini_api_key=""))
    called = False

    class FakeClient:
        class models:
            @staticmethod
            def generate_content(**_kwargs):
                nonlocal called
                called = True
                return type("Resp", (), {"text": "{}"})()

    gs._client = FakeClient()
    gs.settings.gemini_api_key = "fake-key"
    assert gs.is_live is False

    s = OperationalStore()
    ws = WebSocketManager()
    orch = CommandOrchestratorAgent(s, ws, gs, MapsService(), FirebaseService())
    rep = EmergencyReport(
        id="REP-GEM-1",
        disaster_type=DisasterType.FLOOD,
        location_name="Guindy Ward",
        coordinates=Coordinates(lat=13.01, lng=80.22),
        affected_population=800,
        description="Flooding near residential street requiring water and food.",
    )

    # Mock generate_structured returning empty assessments -> DisasterIntelligenceAgent recovers deterministically
    gs.generate_structured = lambda **_kw: (
        DisasterIntelligenceOutput(
            assessments=[],
            total_affected_population=0,
            highest_severity=SeverityLevel.LOW,
            summary="bad",
            ai_provider="gemini",
        ),
        "gemini:test",
    )
    intel = await orch.intelligence_agent.analyze([rep], operation_id="OP-REC")
    assert called is False
    assert len(intel.assessments) == 1
    assert intel.assessments[0].report_id == rep.id
    assert intel.ai_provider == "simulated-deterministic"


def test_weather_service_falls_back_cleanly_on_network_error(monkeypatch):
    import httpx

    ws = WeatherService(Settings(openweather_api_key="fake-owm-key"))

    class FailingClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            raise httpx.TimeoutException("network timeout")

    monkeypatch.setattr(httpx, "Client", FailingClient)
    rep = EmergencyReport(
        id="REP-WX-ERR",
        disaster_type=DisasterType.CYCLONE,
        location_name="Ennore Coast",
        coordinates=Coordinates(lat=13.21, lng=80.32),
        affected_population=1200,
        description="Cyclone wind gusts and heavy rainfall near harbour.",
    )
    assessed = ws.assess_location_weather(rep)
    assert assessed.data_source.value == "simulated"
    assert assessed.rainfall_mm_hr > 0


def test_require_auth_protects_settings_simulation_and_websocket(monkeypatch):
    monkeypatch.setattr(firebase_service.settings, "require_auth", True)
    try:
        assert client.post("/api/settings", json={"demo_mode": False}).status_code == 401
        assert client.post("/api/simulation/reset").status_code == 401
        assert (
            client.post(
                "/api/simulation/custom/start?fast_mode=true",
                json={
                    "disaster_type": "flood",
                    "location_name": "Velachery",
                    "coordinates": {"lat": 12.98, "lng": 80.21},
                    "severity": "high",
                    "affected_population": 500,
                },
            ).status_code
            == 401
        )

        # Unauthenticated WebSocket rejected with 1008
        with pytest.raises(Exception):
            with client.websocket_connect("/api/ws"):
                pass

        # Valid operator bearer secret succeeds for REST and WS
        secret = firebase_service.settings.operator_api_secret
        ok_settings = client.post(
            "/api/settings",
            json={"demo_mode": True},
            headers={"Authorization": f"Bearer {secret}"},
        )
        assert ok_settings.status_code == 200

        with client.websocket_connect(f"/api/ws?token={secret}") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "initial_state"
    finally:
        monkeypatch.setattr(firebase_service.settings, "require_auth", False)


def test_custom_simulation_short_description_and_sanitization():
    resp = client.post(
        "/api/simulation/custom/start?fast_mode=true",
        json={
            "disaster_type": "infrastructure_collapse",
            "location_name": "<script>Port</script> Gate",
            "coordinates": {"lat": 13.128, "lng": 80.278},
            "severity": "high",
            "affected_population": 900,
            "description": "short",
            "simulate_road_blockage": False,
            "auto_dispatch": False,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "awaiting_approval"
    assert "<" not in body["intelligence"]["assessments"][0]["location_name"]


def test_allocator_empty_warehouses_and_multistop_vrp_origin_and_vehicle_release():
    item = DisasterIntelligenceItem(
        report_id="REP-EMPTY",
        location_name="Isolated Ward",
        coordinates=Coordinates(lat=13.0, lng=80.2),
        disaster_type=DisasterType.FLOOD,
        severity=SeverityLevel.HIGH,
        urgency_score=75,
        affected_population=500,
        estimated_vulnerable_population=100,
        priority_rank=1,
        required_resources={ResourceType.WATER_LITERS: 200},
        key_risks=["Flood"],
        reasoning="Test empty warehouse guard",
    )
    empty_plan = allocate_resources([item], {})
    assert empty_plan.allocations == []
    assert empty_plan.total_units_allocated == 0
    assert len(empty_plan.shortages) == 1
    assert empty_plan.shortages[0].shortfall_units == 200

    # Multi-stop VRP must preserve warehouse origin_warehouse_id on leg 2+
    wh = Warehouse(
        id="wh-central",
        name="Central Depot",
        coordinates=Coordinates(lat=13.0067, lng=80.2206),
        inventory={rt: 5000 for rt in ResourceType},
    )
    veh = Vehicle(
        id="veh-01",
        callsign="RESQ-AMP-01",
        vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
        capacity_units=5000,
        current_coordinates=wh.coordinates,
        home_warehouse_id="wh-central",
    )
    a1 = ResourceAllocation(
        location_id="REP-1",
        location_name="Stop One",
        warehouse_id="wh-central",
        warehouse_name=wh.name,
        allocated={ResourceType.FOOD_KITS: 100},
        requested={ResourceType.FOOD_KITS: 100},
        fulfillment_pct=100.0,
        priority_rank=1,
    )
    a2 = ResourceAllocation(
        location_id="REP-2",
        location_name="Stop Two",
        warehouse_id="wh-central",
        warehouse_name=wh.name,
        allocated={ResourceType.FOOD_KITS: 100},
        requested={ResourceType.FOOD_KITS: 100},
        fulfillment_pct=100.0,
        priority_rank=2,
    )
    as1 = VehicleAssignment(
        vehicle_id="veh-01",
        callsign="RESQ-AMP-01",
        vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
        warehouse_id="wh-central",
        target_location_id="REP-1",
        target_location_name="Stop One",
        assigned_load_units=100,
        capacity_units=5000,
        utilization_pct=2.0,
    )
    as2 = VehicleAssignment(
        vehicle_id="veh-01",
        callsign="RESQ-AMP-01",
        vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
        warehouse_id="wh-central",
        target_location_id="REP-2",
        target_location_name="Stop Two",
        assigned_load_units=100,
        capacity_units=5000,
        utilization_pct=2.0,
    )
    route_out = solve_relief_routes(
        allocations=[a1, a2],
        assignments=[as1, as2],
        warehouses={"wh-central": wh},
        vehicles={"veh-01": veh},
        location_coords={
            "REP-1": Coordinates(lat=12.99, lng=80.22),
            "REP-2": Coordinates(lat=12.98, lng=80.21),
        },
        blockages=[],
        maps_service=MapsService(),
    )
    assert route_out.solver_status == "OPTIMAL"
    assert len(route_out.routes) == 2
    assert all(r.origin_warehouse_id == "wh-central" for r in route_out.routes)
    assert all(r.origin_name == "Central Depot" for r in route_out.routes)


@pytest.mark.asyncio
async def test_monitoring_does_not_release_multileg_vehicle_until_all_legs_complete():
    s, orch = _make_orchestrator()
    rep1 = EmergencyReport(
        id="REP-ML-1",
        disaster_type=DisasterType.FLOOD,
        location_name="Zone Alpha",
        coordinates=Coordinates(lat=12.99, lng=80.22),
        affected_population=1200,
        description="Flooding in Zone Alpha.",
    )
    rep2 = EmergencyReport(
        id="REP-ML-2",
        disaster_type=DisasterType.FLOOD,
        location_name="Zone Beta",
        coordinates=Coordinates(lat=12.98, lng=80.21),
        affected_population=1200,
        description="Flooding in Zone Beta.",
    )
    s.reports[rep1.id] = rep1
    s.reports[rep2.id] = rep2
    plan = await orch.orchestrate_response([rep1, rep2])

    # Force two legs onto the same vehicle with staggered initial progress
    shared_vid = plan.delivery_schedule[0].vehicle_id
    for item in plan.delivery_schedule:
        item.vehicle_id = shared_vid
        item.vehicle_callsign = s.vehicles[shared_vid].callsign
    for route in plan.route_plan.routes:
        route.vehicle_id = shared_vid
        route.vehicle_callsign = s.vehicles[shared_vid].callsign

    await orch.approve_and_dispatch(plan.operation_id, "Supervisor", "Go")
    plan.delivery_schedule[0].progress_pct = 80.0
    plan.delivery_schedule[1].progress_pct = 20.0

    done = await orch.monitoring_agent.advance_delivery_tick(plan, increment_pct=30.0)
    assert done is False
    assert plan.delivery_schedule[0].progress_pct == 100.0
    assert plan.delivery_schedule[1].progress_pct == 50.0
    assert s.vehicles[shared_vid].status != VehicleStatus.AVAILABLE

    done2 = await orch.monitoring_agent.advance_delivery_tick(plan, increment_pct=60.0)
    assert done2 is True
    assert s.vehicles[shared_vid].status == VehicleStatus.AVAILABLE
