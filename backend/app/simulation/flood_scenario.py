"""Realistic 3-location Flood Emergency Simulation Runner."""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, List, Optional

from app.agents.command_orchestrator import CommandOrchestratorAgent
from app.models.schemas import (
    Coordinates,
    DisasterType,
    EmergencyReport,
    EmergencyReportCreate,
    OperationStatus,
    RoadBlockage,
    SimulationStatus,
)
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager

logger = logging.getLogger(__name__)


def build_flood_scenario_reports() -> List[EmergencyReportCreate]:
    """Three realistic flood emergency reports across distinct urban/peri-urban zones."""
    return [
        EmergencyReportCreate(
            disaster_type=DisasterType.FLOOD,
            location_name="Velachery Low-Lying Basin",
            coordinates=Coordinates(lat=12.9815, lng=80.2180),
            affected_population=5200,
            description=(
                "Severe flash flood submerged ground floors and cut off primary hospital clinic access. "
                "Water rising rapidly; 400+ elderly and dialysis patients stranded without clean water."
            ),
            vulnerable_groups=["elderly", "hospital patients", "infants"],
            reported_by="Simulated District Flood Sensor & Ward 178 Desk",
            is_simulated=True,
        ),
        EmergencyReportCreate(
            disaster_type=DisasterType.FLOOD,
            location_name="Mudichur Riverfront Settlement",
            coordinates=Coordinates(lat=12.9120, lng=80.0680),
            affected_population=3400,
            description=(
                "Severe embankment overflow flooded residential streets and forced evacuation to school shelters. "
                "Power outage reported; urgent food, blankets, and rescue boat deployment required."
            ),
            vulnerable_groups=["children", "pregnant women"],
            reported_by="Simulated Municipal Emergency Desk",
            is_simulated=True,
        ),
        EmergencyReportCreate(
            disaster_type=DisasterType.FLOOD,
            location_name="North Harbour Industrial Ward",
            coordinates=Coordinates(lat=13.1280, lng=80.2780),
            affected_population=1850,
            description=(
                "Heavy waterlogging isolated coastal housing blocks with rising tidal backflow. "
                "Requires clean drinking water, medical first-aid kits, and utility vehicle support."
            ),
            vulnerable_groups=["shift workers", "elderly"],
            reported_by="Simulated Coastal Watch Post",
            is_simulated=True,
        ),
    ]


class FloodSimulationRunner:
    """Executes the 14-step end-to-end Flood Emergency Simulation with real-time broadcasts."""

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        orchestrator: CommandOrchestratorAgent,
    ) -> None:
        self.store = store
        self.ws = ws
        self.orchestrator = orchestrator
        self._pre_task: Optional[asyncio.Task] = None
        self._delivery_tasks: Dict[str, asyncio.Task] = {}

    def cancel_all(self) -> None:
        """Cancel any active pre-approval or post-approval simulation background tasks."""
        if self._pre_task and not self._pre_task.done():
            self._pre_task.cancel()
        self._pre_task = None
        for task in list(self._delivery_tasks.values()):
            if not task.done():
                task.cancel()
        self._delivery_tasks.clear()

    async def _update_sim_status(
        self,
        step_index: int,
        phase: str,
        message: str,
        running: bool = True,
        operation_id: Optional[str] = None,
        blocked: Optional[bool] = None,
    ) -> None:
        current = self.store.simulation_status
        self.store.simulation_status = SimulationStatus(
            running=running,
            phase=phase,
            step_index=step_index,
            total_steps=14,
            operation_id=operation_id if operation_id is not None else current.operation_id,
            blocked_road_simulated=blocked if blocked is not None else current.blocked_road_simulated,
            message=message,
            is_simulated=True,
        )
        await self.ws.broadcast("simulation_progress", self.store.simulation_status.model_dump())

    async def start_flood_simulation(self, fast_mode: bool = False) -> SimulationStatus:
        """Reset state and run steps 1-11 asynchronously, pausing at Human Approval."""
        if self._pre_task and not self._pre_task.done():
            self._pre_task.cancel()
            try:
                await self._pre_task
            except asyncio.CancelledError:
                pass
        self.cancel_all()

        self.store.reset_for_simulation()
        delay = 0.05 if fast_mode else 0.45

        async def _run_pre_approval() -> None:
            try:
                # Step 1: Receive emergency reports from 3 locations
                await self._update_sim_status(
                    1,
                    "receiving_reports",
                    "Step 1/14: Receiving simulated flood emergency reports from 3 affected locations...",
                    blocked=False,
                )
                created_reports: List[EmergencyReport] = []
                for req in build_flood_scenario_reports():
                    rep = EmergencyReport(id=self.store.new_id("REP"), **req.model_dump())
                    self.store.reports[rep.id] = rep
                    created_reports.append(rep)
                await self.ws.broadcast("state_update", {"event": "reports_received"})
                await asyncio.sleep(delay)

                # Steps 2-7 & 10: Command Orchestrator -> Intelligence -> Resource -> Fleet -> Route -> Plan
                await self._update_sim_status(
                    2,
                    "orchestrating_agents",
                    "Steps 2-7/14: Command Orchestrator activating specialized intelligence, resource, fleet & OR-Tools route agents...",
                )
                plan = await self.orchestrator.orchestrate_response(
                    created_reports,
                    title="SIMULATED: Metro Basin Severe Flood Relief Operation",
                )
                await self._update_sim_status(
                    7,
                    "initial_routes_computed",
                    f"Step 7/14: Initial OR-Tools routes computed ({plan.route_plan.total_distance_km} km across {len(plan.route_plan.routes)} legs).",
                    operation_id=plan.operation_id,
                )
                await asyncio.sleep(delay * 1.4)

                # Step 8: Simulate a blocked road along primary corridor to Velachery
                velachery_report = next(
                    (r for r in created_reports if "Velachery" in r.location_name),
                    created_reports[0],
                )
                blockage = RoadBlockage(
                    id=self.store.new_id("BLK"),
                    name="Guindy–Velachery Arterial (Submerged Bridge)",
                    from_node="wh-central",
                    to_node=velachery_report.id,
                    coordinates=Coordinates(lat=12.9942, lng=80.2194),
                    reason="Simulated 1.4m floodwater inundation and collapsed retaining wall",
                    active=True,
                    is_simulated=True,
                )
                await self._update_sim_status(
                    8,
                    "road_blockage_detected",
                    f"Step 8/14: Simulated road blockage reported on {blockage.name}!",
                    operation_id=plan.operation_id,
                    blocked=True,
                )
                await asyncio.sleep(delay)

                # Step 9-10: Recalculate affected routes & regenerate coordinated relief plan
                await self._update_sim_status(
                    9,
                    "recalculating_routes",
                    "Step 9-10/14: Monitoring Agent triggered OR-Tools route recalculation & updated relief plan...",
                    operation_id=plan.operation_id,
                    blocked=True,
                )
                updated_plan = await self.orchestrator.handle_road_blockage_and_recalculate(
                    blockage, operation_id=plan.operation_id
                )
                await asyncio.sleep(delay)

                # Step 11: Pause for Human Approval
                op_id = updated_plan.operation_id if updated_plan else plan.operation_id
                await self._update_sim_status(
                    11,
                    "awaiting_human_approval",
                    "Step 11/14: Coordinated relief plan ready in Human Approval Centre. Review & approve to dispatch.",
                    running=False,
                    operation_id=op_id,
                    blocked=True,
                )
            except asyncio.CancelledError:
                logger.info("Flood simulation pre-approval task cancelled")
            except Exception as exc:
                logger.exception("Flood simulation failed: %s", exc)
                await self._update_sim_status(
                    0,
                    "error",
                    f"Simulation error: {exc}",
                    running=False,
                )

        if fast_mode:
            await _run_pre_approval()
        else:
            self._pre_task = asyncio.create_task(_run_pre_approval())
        return self.store.simulation_status

    async def start_post_approval_delivery_simulation(
        self, operation_id: str, fast_mode: bool = False
    ) -> None:
        """Steps 12-14: After human approval, advance live telemetry until completion."""
        delay = 0.05 if fast_mode else 1.25

        async def _run_delivery_ticks() -> None:
            from app.services.store import build_simulation_timeline

            try:
                plan = self.store.operations.get(operation_id)
                if not plan:
                    return
                self.store.simulation_timeline = build_simulation_timeline(
                    active_step=6, completed_up_to=5
                )
                await self.ws.broadcast(
                    "simulation_timeline",
                    {"timeline": [t.model_dump() for t in self.store.simulation_timeline]},
                )
                await self._update_sim_status(
                    12,
                    "dispatched",
                    f"Step 12/14: Human approval granted. Dispatching {len(plan.delivery_schedule)} relief convoy(s)...",
                    running=True,
                    operation_id=operation_id,
                )
                await asyncio.sleep(delay)

                for tick in range(1, 5):
                    plan = self.store.operations.get(operation_id)
                    if not plan or plan.status == OperationStatus.REJECTED:
                        return
                    done = await self.orchestrator.monitoring_agent.advance_delivery_tick(
                        plan, increment_pct=34.0
                    )
                    self.store.simulation_timeline = build_simulation_timeline(
                        active_step=7, completed_up_to=6
                    )
                    await self.ws.broadcast(
                        "simulation_timeline",
                        {"timeline": [t.model_dump() for t in self.store.simulation_timeline]},
                    )
                    await self.ws.broadcast(
                        "state_update",
                        {"operation_id": operation_id, "event": "delivery_progress", "tick": tick},
                    )
                    if done:
                        break
                    await self._update_sim_status(
                        13,
                        "delivering",
                        f"Step 13/14: Live fleet telemetry updating (convoy progress tick {tick}/3)...",
                        running=True,
                        operation_id=operation_id,
                    )
                    await asyncio.sleep(delay)

                plan = self.store.operations.get(operation_id)
                if plan:
                    self.orchestrator.record_completed_analytics(plan)
                    self.orchestrator.firebase.persist_operation(
                        "operations", operation_id, plan.model_dump()
                    )
                    self.store.simulation_timeline = build_simulation_timeline(
                        active_step=8, completed_up_to=8
                    )
                    await self.ws.broadcast(
                        "simulation_timeline",
                        {"timeline": [t.model_dump() for t in self.store.simulation_timeline]},
                    )
                    await self.ws.broadcast(
                        "state_update",
                        {"operation_id": operation_id, "event": "operation_completed"},
                    )
                    await self._update_sim_status(
                        14,
                        "completed",
                        f"Step 14/14: Operation {operation_id} completed! Analytics updated.",
                        running=False,
                        operation_id=operation_id,
                    )
            except asyncio.CancelledError:
                logger.info("Post-approval simulation cancelled")
            except Exception as exc:
                logger.exception("Post-approval delivery simulation error: %s", exc)
                await self._update_sim_status(
                    0,
                    "error",
                    f"Delivery simulation error: {exc}",
                    running=False,
                    operation_id=operation_id,
                )

        if fast_mode:
            await _run_delivery_ticks()
        else:
            existing = self._delivery_tasks.get(operation_id)
            if existing and not existing.done():
                existing.cancel()
            self._delivery_tasks[operation_id] = asyncio.create_task(_run_delivery_ticks())
