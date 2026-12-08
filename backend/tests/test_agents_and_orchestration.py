"""Unit & integration tests for individual agents and full multi-agent orchestration."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.command_orchestrator import CommandOrchestratorAgent
from app.models.schemas import (
    Coordinates,
    DisasterType,
    EmergencyReport,
    OperationStatus,
    RoadBlockage,
    VehicleStatus,
)
from app.services.firebase_service import FirebaseService
from app.services.gemini_service import GeminiService
from app.services.maps_service import MapsService
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager
from app.simulation.flood_scenario import FloodSimulationRunner, build_flood_scenario_reports


def _build_orchestrator():
    store = OperationalStore()
    ws = WebSocketManager()
    gemini = GeminiService()
    maps = MapsService()
    firebase = FirebaseService()
    orch = CommandOrchestratorAgent(store, ws, gemini, maps, firebase)
    return store, orch, ws


@pytest.mark.asyncio
async def test_disaster_intelligence_agent_ranks_critical_zone_first():
    store, orch, _ = _build_orchestrator()
    reports = [
        EmergencyReport(
            id="REP-MOD",
            disaster_type=DisasterType.FLOOD,
            location_name="Minor Ward",
            coordinates=Coordinates(lat=13.10, lng=80.25),
            affected_population=300,
            description="Moderate street waterlogging near market road.",
            vulnerable_groups=[],
        ),
        EmergencyReport(
            id="REP-CRIT",
            disaster_type=DisasterType.FLOOD,
            location_name="Hospital Lowland",
            coordinates=Coordinates(lat=12.98, lng=80.21),
            affected_population=6000,
            description="Critical submerged hospital ground floor with trapped elderly patients.",
            vulnerable_groups=["elderly", "hospital patients"],
        ),
    ]
    intel = await orch.intelligence_agent.analyze(reports, operation_id="OP-TEST")
    assert len(intel.assessments) == 2
    assert intel.assessments[0].report_id == "REP-CRIT"
    assert intel.assessments[0].priority_rank == 1
    assert intel.assessments[0].urgency_score > intel.assessments[1].urgency_score
    assert len(store.agent_activities) >= 2


@pytest.mark.asyncio
async def test_full_orchestration_human_approval_gate_and_dispatch():
    store, orch, _ = _build_orchestrator()
    reports = [
        EmergencyReport(id=store.new_id("REP"), **r.model_dump())
        for r in build_flood_scenario_reports()
    ]
    for r in reports:
        store.reports[r.id] = r

    initial_water_total = sum(wh.inventory["water_liters"] for wh in store.warehouses.values())
    plan = await orch.orchestrate_response(reports)

    # Safety check: inventory must NOT be deducted before human approval
    assert plan.status == OperationStatus.AWAITING_APPROVAL
    assert plan.requires_human_approval is True
    assert sum(wh.inventory["water_liters"] for wh in store.warehouses.values()) == initial_water_total
    assert all(v.status == VehicleStatus.AVAILABLE for v in store.vehicles.values())

    # Simulate road blockage & verify route recalculation
    blk = RoadBlockage(
        id=store.new_id("BLK"),
        name="Velachery Bridge Closure",
        from_node="wh-central",
        to_node=reports[0].id,
        coordinates=Coordinates(lat=12.9942, lng=80.2194),
        reason="Bridge submerged",
        active=True,
    )
    recalculated = await orch.handle_road_blockage_and_recalculate(blk, operation_id=plan.operation_id)
    assert recalculated is not None
    assert recalculated.route_plan.recalculated is True
    assert "Velachery Bridge Closure" in recalculated.route_plan.active_blockages_considered

    # Human approves plan -> inventory committed & vehicles dispatched
    dispatched = await orch.approve_and_dispatch(
        plan.operation_id, operator_name="Cmdr. Test", notes="Verified corridor"
    )
    assert dispatched.status == OperationStatus.DISPATCHED
    assert dispatched.approved_by == "Cmdr. Test"
    assert sum(wh.inventory["water_liters"] for wh in store.warehouses.values()) < initial_water_total
    assert any(v.status == VehicleStatus.EN_ROUTE for v in store.vehicles.values())


@pytest.mark.asyncio
async def test_flood_simulation_runner_end_to_end_fast_mode():
    store, orch, ws = _build_orchestrator()
    runner = FloodSimulationRunner(store, ws, orch)
    status = await runner.start_flood_simulation(fast_mode=True)

    assert status.phase == "awaiting_human_approval"
    assert status.step_index == 11
    assert status.blocked_road_simulated is True
    assert status.operation_id is not None
    assert len(store.reports) == 3

    # Approve and run post-approval telemetry to completion
    await orch.approve_and_dispatch(status.operation_id, operator_name="Judge Operator")
    await runner.start_post_approval_delivery_simulation(status.operation_id, fast_mode=True)

    final_plan = store.operations[status.operation_id]
    assert final_plan.status == OperationStatus.COMPLETED
    assert store.simulation_status.phase == "completed"
    assert any(a.operation_id == status.operation_id for a in store.analytics)
