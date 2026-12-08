"""REST and WebSocket API routes for ResQSwarm."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status

logger = logging.getLogger(__name__)

from app.agents.command_orchestrator import CommandOrchestratorAgent
from app.config import get_settings
from app.models.schemas import (
    AgentActivityEvent,
    AgentSummary,
    ApprovalDecisionRequest,
    CustomSimulationRequest,
    DashboardSummary,
    DecisionExplanationItem,
    DemoPresentationStatus,
    EmergencyReport,
    EmergencyReportCreate,
    EmergencyShelter,
    Hospital,
    ImpactSummary,
    IncidentAnalyticsRecord,
    MonitoringAlert,
    OperationStatus,
    ReliefPlan,
    RoadBlockage,
    RoadBlockageCreate,
    SafeSettingsView,
    SettingsUpdateRequest,
    SimulationStatus,
    Vehicle,
    Warehouse,
    WeatherIntelligenceOutput,
    WhatIfResult,
)
from app.services.firebase_service import firebase_service, require_operator
from app.services.gemini_service import GeminiService
from app.services.maps_service import MapsService
from app.services.store import store
from app.services.weather_service import WeatherService
from app.services.ws_manager import ws_manager
from app.simulation.flood_scenario import FloodSimulationRunner
from app.simulation.hackathon_demo import HackathonDemoController

router = APIRouter(prefix="/api", tags=["ResQSwarm"])

_gemini = GeminiService()
_maps = MapsService()
_weather = WeatherService()
orchestrator = CommandOrchestratorAgent(
    store=store,
    ws=ws_manager,
    gemini=_gemini,
    maps_service=_maps,
    firebase=firebase_service,
    weather_service=_weather,
)
sim_runner = FloodSimulationRunner(store=store, ws=ws_manager, orchestrator=orchestrator)
demo_controller = HackathonDemoController(
    store=store, ws=ws_manager, orchestrator=orchestrator, flood_runner=sim_runner
)


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "app": "ResQSwarm",
        "demo_mode": settings.demo_mode or not settings.has_gemini_key,
        "services": {
            "gemini": "live" if _gemini.is_live else "mock-adapter",
            "google_maps": "live" if _maps.is_live else "mock-graph-adapter",
            "firebase": "live" if firebase_service.is_live else "local-simulated-adapter",
            "weather": "live" if _weather.is_live_configured else "simulated-adapter",
            "ortools": "active",
        },
        "websocket_clients": ws_manager.active_count,
    }


@router.get("/state")
async def get_full_state() -> Dict[str, Any]:
    """Return consolidated operational state snapshot for initial load or resync."""
    return {
        "summary": store.get_dashboard_summary().model_dump(),
        "reports": [r.model_dump() for r in store.reports.values()],
        "warehouses": [w.model_dump() for w in store.warehouses.values()],
        "hospitals": [h.model_dump() for h in store.hospitals.values()],
        "shelters": [s.model_dump() for s in store.shelters.values()],
        "vehicles": [v.model_dump() for v in store.vehicles.values()],
        "road_blockages": [b.model_dump() for b in store.road_blockages.values()],
        "operations": [op.model_dump() for op in store.operations.values()],
        "agent_activities": [a.model_dump() for a in store.agent_activities[-100:]],
        "agent_summaries": [s.model_dump() for s in store.get_agent_summaries()],
        "alerts": [al.model_dump() for al in store.alerts[:30]],
        "analytics": [an.model_dump() for an in store.analytics],
        "simulation": store.simulation_status.model_dump(),
        "simulation_timeline": [t.model_dump() for t in store.simulation_timeline],
        "weather": store.weather_output.model_dump() if store.weather_output else None,
        "decision_explanations": [d.model_dump() for d in store.decision_explanations],
        "demo": store.demo_status.model_dump(),
        "what_if": store.what_if_result.model_dump() if store.what_if_result else None,
        "impact": store.compute_impact_summary().model_dump(),
    }


@router.get("/dashboard/summary", response_model=DashboardSummary)
async def get_dashboard_summary() -> DashboardSummary:
    return store.get_dashboard_summary()


@router.get("/reports", response_model=List[EmergencyReport])
async def list_reports() -> List[EmergencyReport]:
    return list(store.reports.values())


@router.post("/reports", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_and_analyze_report(
    payload: EmergencyReportCreate,
    auto_orchestrate: bool = Query(default=True),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> Dict[str, Any]:
    report = EmergencyReport(id=store.new_id("REP"), **payload.model_dump())
    store.reports[report.id] = report
    firebase_service.persist_operation("reports", report.id, report.model_dump())
    await ws_manager.broadcast("state_update", {"event": "report_created", "report_id": report.id})

    plan: Optional[ReliefPlan] = None
    if auto_orchestrate:
        # Orchestrate all unresolved reports together or just this new report
        pending_reports = [
            r for r in store.reports.values() if r.status in ("reported", "analyzed")
        ]
        plan = await orchestrator.orchestrate_response(pending_reports or [report])

    return {
        "report": store.reports[report.id].model_dump(),
        "operation": plan.model_dump() if plan else None,
    }


@router.post("/orchestrate", response_model=ReliefPlan)
async def orchestrate_pending_reports(
    report_ids: Optional[List[str]] = None,
    _operator: Dict[str, Any] = Depends(require_operator),
) -> ReliefPlan:
    if report_ids:
        selected = [store.reports[rid] for rid in report_ids if rid in store.reports]
    else:
        selected = [r for r in store.reports.values() if r.status != "resolved"]

    if not selected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active emergency reports available to orchestrate.",
        )
    return await orchestrator.orchestrate_response(selected)


@router.get("/warehouses", response_model=List[Warehouse])
async def list_warehouses() -> List[Warehouse]:
    return list(store.warehouses.values())


@router.get("/vehicles", response_model=List[Vehicle])
async def list_vehicles() -> List[Vehicle]:
    return list(store.vehicles.values())


@router.get("/blockages", response_model=List[RoadBlockage])
async def list_blockages() -> List[RoadBlockage]:
    return list(store.road_blockages.values())


@router.post("/blockages", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def simulate_road_blockage(
    payload: RoadBlockageCreate,
    operation_id: Optional[str] = Query(default=None),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> Dict[str, Any]:
    blockage = RoadBlockage(
        id=store.new_id("BLK"),
        name=payload.name,
        from_node=payload.from_node,
        to_node=payload.to_node,
        coordinates=payload.coordinates,
        reason=payload.reason,
        active=True,
        is_simulated=True,
    )
    updated_plan = await orchestrator.handle_road_blockage_and_recalculate(
        blockage, operation_id=operation_id
    )
    return {
        "blockage": blockage.model_dump(),
        "updated_operation": updated_plan.model_dump() if updated_plan else None,
    }


@router.get("/operations", response_model=List[ReliefPlan])
async def list_operations() -> List[ReliefPlan]:
    return list(store.operations.values())


@router.get("/operations/{operation_id}", response_model=ReliefPlan)
async def get_operation(operation_id: str) -> ReliefPlan:
    plan = store.operations.get(operation_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Operation not found")
    return plan


@router.post("/operations/{operation_id}/approve", response_model=ReliefPlan)
async def approve_operation(
    operation_id: str,
    decision: ApprovalDecisionRequest,
    simulate_delivery: bool = Query(default=True),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> ReliefPlan:
    try:
        plan = await orchestrator.approve_and_dispatch(
            operation_id=operation_id,
            operator_name=decision.operator_name,
            notes=decision.notes,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if simulate_delivery:
        await sim_runner.start_post_approval_delivery_simulation(operation_id, fast_mode=False)
    else:
        from app.services.store import build_simulation_timeline
        store.simulation_timeline = build_simulation_timeline(active_step=7, completed_up_to=6)
    orchestrator.refresh_decision_explanations(plan, store.weather_output)
    return plan


@router.post("/operations/{operation_id}/reject", response_model=ReliefPlan)
async def reject_operation(
    operation_id: str,
    decision: ApprovalDecisionRequest,
    _operator: Dict[str, Any] = Depends(require_operator),
) -> ReliefPlan:
    try:
        return await orchestrator.reject_plan(
            operation_id=operation_id,
            operator_name=decision.operator_name,
            reason=decision.notes or "Rejected by human command supervisor",
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/operations/{operation_id}/advance-delivery", response_model=ReliefPlan)
async def advance_delivery(
    operation_id: str,
    _operator: Dict[str, Any] = Depends(require_operator),
) -> ReliefPlan:
    """Manually step delivery progress (useful for testing or deterministic progression)."""
    plan = store.operations.get(operation_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Operation not found")
    if plan.status not in (OperationStatus.DISPATCHED, OperationStatus.IN_PROGRESS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Operation must be approved & dispatched before advancing delivery",
        )
    done = await orchestrator.monitoring_agent.advance_delivery_tick(plan, increment_pct=50.0)
    from app.services.store import build_simulation_timeline
    if done:
        orchestrator.record_completed_analytics(plan)
        store.simulation_timeline = build_simulation_timeline(active_step=8, completed_up_to=8)
    else:
        store.simulation_timeline = build_simulation_timeline(active_step=7, completed_up_to=6)
    firebase_service.persist_operation("operations", operation_id, plan.model_dump())
    await ws_manager.broadcast("state_update", {"operation_id": operation_id, "event": "delivery_progress"})
    return plan


@router.get("/agents/activity", response_model=List[AgentActivityEvent])
async def get_agent_activity(limit: int = Query(default=60, ge=1, le=200)) -> List[AgentActivityEvent]:
    return store.agent_activities[-limit:]


@router.get("/agents/summary", response_model=List[AgentSummary])
async def get_agent_summaries() -> List[AgentSummary]:
    return store.get_agent_summaries()


@router.get("/hospitals", response_model=List[Hospital])
async def list_hospitals() -> List[Hospital]:
    return list(store.hospitals.values())


@router.get("/shelters", response_model=List[EmergencyShelter])
async def list_shelters() -> List[EmergencyShelter]:
    return list(store.shelters.values())


@router.post("/simulation/custom/start", response_model=ReliefPlan)
async def start_custom_simulation(
    payload: CustomSimulationRequest,
    fast_mode: bool = Query(default=False),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> ReliefPlan:
    return await demo_controller.run_custom_simulation(
        disaster_type=payload.disaster_type.value,
        location_name=payload.location_name,
        coordinates=payload.coordinates,
        severity=payload.severity,
        affected_population=payload.affected_population,
        description=payload.description,
        simulate_road_blockage=payload.simulate_road_blockage,
        auto_dispatch=payload.auto_dispatch,
        fast_mode=fast_mode,
    )


@router.get("/settings", response_model=SafeSettingsView)
async def get_safe_settings() -> SafeSettingsView:
    s = get_settings()
    return SafeSettingsView(
        app_env=s.app_env,
        demo_mode=s.demo_mode,
        require_auth=s.require_auth,
        gemini_configured=s.has_gemini_key,
        google_maps_configured=s.has_maps_key,
        firebase_configured=s.has_firebase_config,
        weather_configured=s.has_weather_key,
        ortools_active=True,
    )


@router.post("/settings", response_model=SafeSettingsView)
async def update_safe_settings(
    payload: SettingsUpdateRequest,
    _operator: Dict[str, Any] = Depends(require_operator),
) -> SafeSettingsView:
    s = get_settings()
    if payload.demo_mode is not None:
        s.demo_mode = payload.demo_mode
    return await get_safe_settings()


@router.get("/alerts", response_model=List[MonitoringAlert])
async def get_alerts() -> List[MonitoringAlert]:
    return store.alerts


@router.get("/analytics", response_model=List[IncidentAnalyticsRecord])
async def get_analytics() -> List[IncidentAnalyticsRecord]:
    return store.analytics


@router.post("/simulation/flood/start", response_model=SimulationStatus)
async def start_flood_simulation(
    fast_mode: bool = Query(default=False),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> SimulationStatus:
    return await sim_runner.start_flood_simulation(fast_mode=fast_mode)


@router.get("/simulation/status", response_model=SimulationStatus)
async def get_simulation_status() -> SimulationStatus:
    return store.simulation_status


@router.post("/simulation/reset", response_model=Dict[str, str])
async def reset_simulation(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> Dict[str, str]:
    await demo_controller.reset_demo()
    return {"status": "reset"}


@router.get("/weather", response_model=Optional[WeatherIntelligenceOutput])
async def get_weather_intelligence() -> Optional[WeatherIntelligenceOutput]:
    return store.weather_output


@router.get("/decisions", response_model=List[DecisionExplanationItem])
async def get_decision_explanations() -> List[DecisionExplanationItem]:
    return store.decision_explanations


@router.get("/impact", response_model=ImpactSummary)
async def get_impact_summary() -> ImpactSummary:
    return store.compute_impact_summary()


@router.get("/demo/status", response_model=DemoPresentationStatus)
async def get_demo_status() -> DemoPresentationStatus:
    return store.demo_status


@router.post("/demo/start", response_model=DemoPresentationStatus)
async def start_hackathon_demo(
    auto_advance: bool = Query(default=True),
    step_delay: float = Query(default=2.2, ge=0.1, le=10.0),
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.start_demo(auto_advance=auto_advance, step_delay=step_delay)


@router.post("/demo/pause", response_model=DemoPresentationStatus)
async def pause_hackathon_demo(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.pause_demo()


@router.post("/demo/resume", response_model=DemoPresentationStatus)
async def resume_hackathon_demo(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.resume_demo()


@router.post("/demo/next", response_model=DemoPresentationStatus)
async def next_hackathon_demo_stage(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.next_stage()


@router.post("/demo/prev", response_model=DemoPresentationStatus)
async def prev_hackathon_demo_stage(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.previous_stage()


@router.post("/demo/reset", response_model=DemoPresentationStatus)
async def reset_hackathon_demo(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> DemoPresentationStatus:
    return await demo_controller.reset_demo()


@router.post("/demo/what-if", response_model=WhatIfResult)
async def trigger_what_if_flood(
    _operator: Dict[str, Any] = Depends(require_operator),
) -> WhatIfResult:
    return await demo_controller.trigger_what_if_flood_worsens()


def _is_ws_origin_allowed(origin: Optional[str]) -> bool:
    if not origin:
        return True
    cleaned = origin.strip().rstrip("/")
    if cleaned in ("http://testserver", "https://testserver"):
        return True
    settings = get_settings()
    if cleaned in settings.cors_origin_list:
        return True
    if settings.cors_origin_regex and re.match(settings.cors_origin_regex, cleaned):
        return True
    return False


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if not _is_ws_origin_allowed(origin):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    try:
        firebase_service.verify_websocket_auth(websocket)
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(websocket)
    try:
        # Send initial state snapshot on connect
        await websocket.send_json(
            {
                "type": "initial_state",
                "payload": {
                    "summary": store.get_dashboard_summary().model_dump(),
                    "simulation": store.simulation_status.model_dump(),
                },
            }
        )
        while True:
            # Keep connection alive and accept optional ping messages
            msg = await websocket.receive_text()
            if len(msg) <= 256 and msg == "ping":
                await websocket.send_json({"type": "pong", "payload": {}})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as exc:
        logger.debug("WebSocket session terminated: %s", exc)
        await ws_manager.disconnect(websocket)
