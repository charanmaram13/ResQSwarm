"""A. Command Orchestrator Agent: coordinates all 6 specialized agents end-to-end."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.agents.base import BaseAgent
from app.agents.disaster_detection import DisasterDetectionAgent
from app.agents.disaster_intelligence import DisasterIntelligenceAgent
from app.agents.fleet_management import FleetManagementAgent
from app.agents.monitoring import MonitoringAgent
from app.agents.relief_coordination import ReliefCoordinationAgent
from app.agents.resource_management import ResourceManagementAgent
from app.agents.route_optimization import RouteOptimizationAgent
from app.agents.weather_intelligence import WeatherIntelligenceAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    DecisionExplanationItem,
    EmergencyReport,
    IncidentAnalyticsRecord,
    OperationStatus,
    ReliefPlan,
    ResourceType,
    RoadBlockage,
    VehicleStatus,
    WeatherIntelligenceOutput,
    utc_now_iso,
)
from app.services.firebase_service import FirebaseService
from app.services.gemini_service import GeminiService
from app.services.maps_service import MapsService
from app.services.store import OperationalStore
from app.services.weather_service import WeatherService
from app.services.ws_manager import WebSocketManager


class CommandOrchestratorAgent(BaseAgent):
    """Master coordinator orchestrating the multi-agent emergency response swarm."""

    agent_name = AgentName.COMMAND_ORCHESTRATOR
    display_name = "Command Orchestrator Agent"

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        gemini: GeminiService,
        maps_service: MapsService,
        firebase: FirebaseService,
        weather_service: Optional[WeatherService] = None,
    ) -> None:
        super().__init__(store, ws)
        self.firebase = firebase
        self.detection_agent = DisasterDetectionAgent(store, ws)
        self.weather_agent = WeatherIntelligenceAgent(
            store, ws, weather_service or WeatherService()
        )
        self.intelligence_agent = DisasterIntelligenceAgent(store, ws, gemini)
        self.resource_agent = ResourceManagementAgent(store, ws)
        self.fleet_agent = FleetManagementAgent(store, ws)
        self.route_agent = RouteOptimizationAgent(store, ws, maps_service)
        self.relief_agent = ReliefCoordinationAgent(store, ws, gemini)
        self.monitoring_agent = MonitoringAgent(store, ws)

    async def orchestrate_response(
        self,
        reports: List[EmergencyReport],
        title: Optional[str] = None,
    ) -> ReliefPlan:
        """Execute full swarm pipeline from emergency reports to human-gated relief plan."""
        if not reports:
            raise ValueError("At least one emergency report is required for orchestration.")

        async with self.store.lock:
            operation_id = self.store.new_id("OP")
            op_title = title or (
                f"{reports[0].disaster_type.value.replace('_', ' ').title()} Response — "
                f"{len(reports)} Affected Zone(s)"
            )

            await self.emit_activity(
                task=f"Initiating multi-agent emergency coordination for {len(reports)} report(s)",
                status=AgentStatus.WORKING,
                operation_id=operation_id,
                input_summary={
                    "operation_id": operation_id,
                    "report_ids": [r.id for r in reports],
                    "locations": [r.location_name for r in reports],
                },
                decisions_made=[
                    "Activated Disaster Intelligence -> Resource -> Fleet -> Route -> Relief Coordination pipeline"
                ],
                reasoning="Command Orchestrator decomposed incoming incident reports into specialized agent stages.",
            )

            # Stage 0a: Disaster Detection
            reports = await self.detection_agent.detect(reports, operation_id=operation_id)

            # Stage 0b: Weather Intelligence (when not already evaluated for these exact reports)
            weather_output = self.store.weather_output
            report_ids = {r.id for r in reports}
            if (
                weather_output is None
                or {a.location_id for a in weather_output.assessments} != report_ids
            ):
                weather_output = await self.weather_agent.analyze_weather(
                    reports, rainfall_multiplier=1.0, operation_id=operation_id
                )

            # Stage 1: Disaster Intelligence
            intelligence = await self.intelligence_agent.analyze(reports, operation_id=operation_id)

            # Stage 2: Resource Management
            resource_plan = await self.resource_agent.plan_allocations(intelligence, operation_id=operation_id)

            # Stage 3: Fleet Management
            fleet_plan = await self.fleet_agent.assign_fleet(
                intelligence, resource_plan, operation_id=operation_id
            )

            # Stage 4: Route Optimization (Google OR-Tools)
            route_plan = await self.route_agent.optimize(
                intelligence,
                resource_plan,
                fleet_plan,
                operation_id=operation_id,
                recalculated=False,
            )

            # Stage 5: Relief Coordination (Staged for Human Approval)
            relief_plan = await self.relief_agent.build_relief_plan(
                operation_id=operation_id,
                title=op_title,
                report_ids=[r.id for r in reports],
                intelligence=intelligence,
                resource_plan=resource_plan,
                fleet_plan=fleet_plan,
                route_plan=route_plan,
            )

            self.store.operations[operation_id] = relief_plan
            self.refresh_decision_explanations(relief_plan, weather_output)
            self.firebase.persist_operation("operations", operation_id, relief_plan.model_dump())

            await self.emit_activity(
                task="Unified relief plan assembled and awaiting human command approval",
                status=AgentStatus.COMPLETED,
                operation_id=operation_id,
                output_summary={
                    "operation_id": operation_id,
                    "status": relief_plan.status.value,
                    "deliveries_staged": len(relief_plan.delivery_schedule),
                },
                decisions_made=[
                    f"Staged operation {operation_id} in Human Approval Centre",
                    "Blocked autonomous dispatch pending explicit operator authorization",
                ],
                reasoning="All 6 planning agents converged on a validated, human-supervised response plan.",
            )

        await self.ws.broadcast("state_update", {"operation_id": operation_id, "event": "plan_created"})
        return relief_plan

    async def handle_road_blockage_and_recalculate(
        self,
        blockage: RoadBlockage,
        operation_id: Optional[str] = None,
    ) -> Optional[ReliefPlan]:
        """Register road blockage, alert Monitoring Agent, and recalculate affected routes."""
        async with self.store.lock:
            self.store.road_blockages[blockage.id] = blockage

            target_op: Optional[ReliefPlan] = None
            if operation_id and operation_id in self.store.operations:
                candidate = self.store.operations[operation_id]
                if candidate.status not in (OperationStatus.COMPLETED, OperationStatus.REJECTED):
                    target_op = candidate
            else:
                # Find most recent active or awaiting-approval operation
                candidates = [
                    op
                    for op in self.store.operations.values()
                    if op.status in (
                        OperationStatus.AWAITING_APPROVAL,
                        OperationStatus.APPROVED,
                        OperationStatus.DISPATCHED,
                        OperationStatus.IN_PROGRESS,
                    )
                ]
                if candidates:
                    target_op = candidates[-1]

            await self.monitoring_agent.report_blockage_disruption(
                blockage, operation_id=target_op.operation_id if target_op else None
            )

            if target_op is None:
                updated_plan = None
            else:
                await self.emit_activity(
                    task=f"Triggering dynamic route recalculation for {target_op.operation_id}",
                    status=AgentStatus.WORKING,
                    operation_id=target_op.operation_id,
                    input_summary={"blockage": blockage.name},
                    decisions_made=[f"Requested Route Optimisation Agent to bypass {blockage.name}"],
                    reasoning="Monitoring Agent escalated corridor closure requiring immediate re-optimization.",
                )

                new_route_plan = await self.route_agent.optimize(
                    target_op.intelligence,
                    target_op.resource_plan,
                    target_op.fleet_plan,
                    operation_id=target_op.operation_id,
                    recalculated=True,
                )

                updated_plan = await self.relief_agent.build_relief_plan(
                    operation_id=target_op.operation_id,
                    title=target_op.title,
                    report_ids=target_op.report_ids,
                    intelligence=target_op.intelligence,
                    resource_plan=target_op.resource_plan,
                    fleet_plan=target_op.fleet_plan,
                    route_plan=new_route_plan,
                    existing_plan=target_op,
                )

                self.store.operations[target_op.operation_id] = updated_plan
                self.refresh_decision_explanations(updated_plan, self.store.weather_output)
                self.firebase.persist_operation("operations", target_op.operation_id, updated_plan.model_dump())

        if updated_plan is None:
            await self.ws.broadcast("state_update", {"event": "blockage_added", "blockage_id": blockage.id})
            return None

        await self.ws.broadcast(
            "state_update",
            {"operation_id": updated_plan.operation_id, "event": "routes_recalculated"},
        )
        return updated_plan

    async def approve_and_dispatch(
        self,
        operation_id: str,
        operator_name: str,
        notes: str = "",
    ) -> ReliefPlan:
        """Human-in-the-loop approval gate: commits warehouse inventory and dispatches fleet."""
        async with self.store.lock:
            plan = self.store.operations.get(operation_id)
            if not plan:
                raise KeyError(f"Operation {operation_id} not found")
            if plan.status != OperationStatus.AWAITING_APPROVAL:
                raise ValueError(f"Operation {operation_id} is in status '{plan.status.value}', cannot approve")

            # Validate sufficient warehouse inventory and available fleet BEFORE mutating state
            required_by_wh: Dict[str, Dict[ResourceType, int]] = {}
            for alloc in plan.resource_plan.allocations:
                wh = self.store.warehouses.get(alloc.warehouse_id)
                if not wh:
                    raise ValueError(f"Warehouse '{alloc.warehouse_id}' unavailable for dispatch")
                wh_reqs = required_by_wh.setdefault(alloc.warehouse_id, {})
                for rt, qty in alloc.allocated.items():
                    wh_reqs[rt] = wh_reqs.get(rt, 0) + qty

            for wh_id, reqs in required_by_wh.items():
                wh = self.store.warehouses[wh_id]
                for rt, total_qty in reqs.items():
                    available = wh.inventory.get(rt, 0)
                    if available < total_qty:
                        raise ValueError(
                            f"Insufficient {rt.value} in {wh.name}: needed {total_qty}, available {available}"
                        )

            for veh_id in {item.vehicle_id for item in plan.delivery_schedule}:
                veh = self.store.vehicles.get(veh_id)
                if not veh or veh.status != VehicleStatus.AVAILABLE:
                    status_label = veh.status.value if veh else "missing"
                    raise ValueError(
                        f"Vehicle '{veh_id}' is not available for dispatch (status={status_label})"
                    )

            # Commit inventory deduction atomically after validation
            for alloc in plan.resource_plan.allocations:
                wh = self.store.warehouses[alloc.warehouse_id]
                for rt, qty in alloc.allocated.items():
                    wh.inventory[rt] = wh.inventory.get(rt, 0) - qty

            # Assign fleet vehicles
            for item in plan.delivery_schedule:
                item.status = "en_route"
                veh = self.store.vehicles.get(item.vehicle_id)
                if veh:
                    veh.status = VehicleStatus.EN_ROUTE
                    veh.assigned_operation_id = operation_id
                    veh.assigned_location_name = item.location_name

            plan.status = OperationStatus.DISPATCHED
            plan.approved_by = operator_name
            plan.approved_at = utc_now_iso()
            plan.updated_at = utc_now_iso()

            self.firebase.persist_operation("operations", operation_id, plan.model_dump())

            await self.emit_activity(
                task=f"Human supervisor '{operator_name}' approved relief plan; fleet dispatched",
                status=AgentStatus.COMPLETED,
                operation_id=operation_id,
                input_summary={"operator": operator_name, "notes": notes},
                output_summary={"status": plan.status.value, "vehicles_dispatched": len(plan.delivery_schedule)},
                decisions_made=[
                    f"Committed inventory deduction across {len(plan.resource_plan.allocations)} allocations",
                    f"Dispatched {len(plan.delivery_schedule)} convoy leg(s) under human authorization",
                ],
                reasoning="Human-in-the-loop approval verified. Handing active tracking to Monitoring Agent.",
            )

        await self.ws.broadcast("state_update", {"operation_id": operation_id, "event": "dispatched"})
        return plan

    async def reject_plan(
        self,
        operation_id: str,
        operator_name: str,
        reason: str,
    ) -> ReliefPlan:
        async with self.store.lock:
            plan = self.store.operations.get(operation_id)
            if not plan:
                raise KeyError(f"Operation {operation_id} not found")
            if plan.status != OperationStatus.AWAITING_APPROVAL:
                raise ValueError(f"Operation {operation_id} is in status '{plan.status.value}', cannot reject")

            plan.status = OperationStatus.REJECTED
            plan.rejection_reason = reason or "Rejected by command supervisor"
            plan.updated_at = utc_now_iso()
            for item in plan.delivery_schedule:
                item.status = "cancelled"

            self.firebase.persist_operation("operations", operation_id, plan.model_dump())

            await self.emit_activity(
                task=f"Plan {operation_id} rejected by '{operator_name}'",
                status=AgentStatus.WARNING,
                operation_id=operation_id,
                input_summary={"operator": operator_name, "reason": plan.rejection_reason},
                decisions_made=["Halted dispatch; inventory and vehicles remain unallocated"],
                reasoning=plan.rejection_reason,
            )
        await self.ws.broadcast("state_update", {"operation_id": operation_id, "event": "rejected"})
        return plan

    def record_completed_analytics(self, plan: ReliefPlan) -> None:
        if any(a.operation_id == plan.operation_id for a in self.store.analytics):
            return

        totals: dict[ResourceType, int] = {rt: 0 for rt in ResourceType}
        for alloc in plan.resource_plan.allocations:
            for rt, qty in alloc.allocated.items():
                totals[rt] += qty

        for rep_id in plan.report_ids:
            if rep_id in self.store.reports:
                self.store.reports[rep_id].status = "resolved"

        avg_eta = (
            round(
                sum(d.eta_minutes for d in plan.delivery_schedule) / max(1, len(plan.delivery_schedule)),
                1,
            )
            if plan.delivery_schedule
            else 15.0
        )

        record = IncidentAnalyticsRecord(
            operation_id=plan.operation_id,
            title=plan.title,
            disaster_type=plan.intelligence.assessments[0].disaster_type,
            locations_count=len(plan.intelligence.assessments),
            total_affected_population=plan.intelligence.total_affected_population,
            response_time_minutes=avg_eta,
            resources_distributed=totals,
            total_units_distributed=sum(totals.values()),
            status=OperationStatus.COMPLETED,
            completed_at=utc_now_iso(),
            is_simulated=plan.is_simulated,
        )
        self.store.analytics.insert(0, record)
        self.firebase.persist_operation("analytics", plan.operation_id, record.model_dump())

    def refresh_decision_explanations(
        self,
        plan: ReliefPlan,
        weather: Optional[WeatherIntelligenceOutput] = None,
    ) -> List[DecisionExplanationItem]:
        """Derive factual decision explanations strictly from validated agent & solver outputs."""
        items: List[DecisionExplanationItem] = []

        # 1. Weather Intelligence explanation
        if weather and weather.assessments:
            top_w = max(weather.assessments, key=lambda a: a.rainfall_mm_hr)
            items.append(
                DecisionExplanationItem(
                    id=self.store.new_id("DEC"),
                    operation_id=plan.operation_id,
                    situation_detected=(
                        f"{top_w.risk_level.value.upper()} precipitation risk in {top_w.location_name}"
                    ),
                    data_considered=[
                        f"Rainfall intensity: {top_w.rainfall_mm_hr} mm/hr",
                        f"6h cumulative forecast: {top_w.forecast_6h_rainfall_mm} mm",
                        f"Data source: {top_w.data_source.value.upper()}",
                    ],
                    agent_responsible="Weather Intelligence Agent",
                    decision_made=(
                        f"Classified regional weather threat as {weather.highest_risk.value.upper()} "
                        f"({top_w.risk_trend})"
                    ),
                    reason=top_w.risk_reason,
                    resulting_action="Fed weather risk multiplier into disaster triage and route safety checks.",
                )
            )

        # 2. Disaster Intelligence prioritization explanation
        if plan.intelligence.assessments:
            top_zone = plan.intelligence.assessments[0]
            items.append(
                DecisionExplanationItem(
                    id=self.store.new_id("DEC"),
                    operation_id=plan.operation_id,
                    situation_detected=(
                        f"{len(plan.intelligence.assessments)} active disaster zones affecting "
                        f"{plan.intelligence.total_affected_population:,} residents"
                    ),
                    data_considered=[
                        f"Top urgency score: {top_zone.urgency_score}/100 ({top_zone.severity.value.upper()})",
                        f"Vulnerable population in {top_zone.location_name}: {top_zone.estimated_vulnerable_population:,}",
                        f"AI provider: {plan.intelligence.ai_provider}",
                    ],
                    agent_responsible="Disaster Intelligence Agent",
                    decision_made=f"Assigned Priority #1 to {top_zone.location_name}",
                    reason=top_zone.reasoning,
                    resulting_action="Prioritized resource reservation and primary amphibious fleet assignment for Rank #1.",
                )
            )

        # 3. Resource Management explanation
        if plan.resource_plan.allocations:
            items.append(
                DecisionExplanationItem(
                    id=self.store.new_id("DEC"),
                    operation_id=plan.operation_id,
                    situation_detected=(
                        f"Supply demand across {len(plan.intelligence.assessments)} zones vs 3 regional depots"
                    ),
                    data_considered=[
                        f"Total units allocated: {plan.resource_plan.total_units_allocated:,}",
                        f"Shortfall items flagged: {len(plan.resource_plan.shortages)}",
                        f"Allocations generated: {len(plan.resource_plan.allocations)}",
                    ],
                    agent_responsible="Resource Management Agent",
                    decision_made="Matched nearest regional hub stock in strict priority order",
                    reason=plan.resource_plan.reasoning,
                    resulting_action="Reserved non-negative stock quantities without over-allocation; staged for human sign-off.",
                )
            )

        # 4. Route Optimisation & Road Closure adaptation
        if plan.route_plan.routes:
            rerouted_legs = [r for r in plan.route_plan.routes if r.avoids_blockages]
            items.append(
                DecisionExplanationItem(
                    id=self.store.new_id("DEC"),
                    operation_id=plan.operation_id,
                    situation_detected=(
                        f"{len(plan.route_plan.active_blockages_considered)} active corridor closure(s) impacting delivery legs"
                        if plan.route_plan.active_blockages_considered
                        else "Primary road corridors open across regional network"
                    ),
                    data_considered=[
                        f"OR-Tools solver status: {plan.route_plan.solver_status}",
                        f"Total route distance: {plan.route_plan.total_distance_km} km",
                        f"Estimated total travel time: {plan.route_plan.total_estimated_duration_min} min",
                    ],
                    agent_responsible="Route Optimisation Agent (OR-Tools)",
                    decision_made=(
                        f"Recalculated {len(rerouted_legs)} bypass route(s) avoiding {', '.join(plan.route_plan.active_blockages_considered)}"
                        if rerouted_legs
                        else f"Computed {len(plan.route_plan.routes)} shortest feasible delivery leg(s)"
                    ),
                    reason=plan.route_plan.reasoning,
                    resulting_action="Updated convoy waypoints and delivery ETAs in coordinated relief plan.",
                )
            )

        # 5. Human-in-the-loop gate
        items.append(
            DecisionExplanationItem(
                id=self.store.new_id("DEC"),
                operation_id=plan.operation_id,
                situation_detected=f"Coordinated plan {plan.operation_id} ready for operational execution",
                data_considered=[
                    f"Delivery legs staged: {len(plan.delivery_schedule)}",
                    f"Vehicles assigned: {len(plan.fleet_plan.assignments)}",
                    f"Current gate status: {plan.status.value}",
                ],
                agent_responsible="Relief Coordination Agent",
                decision_made="Held physical dispatch behind mandatory human supervisor approval",
                reason="Safety policy prohibits autonomous AI dispatch of emergency vehicles or inventory.",
                resulting_action=(
                    "Awaiting operator Approve/Reject decision."
                    if plan.status == OperationStatus.AWAITING_APPROVAL
                    else f"Plan status updated to {plan.status.value}."
                ),
            )
        )

        self.store.decision_explanations = items
        return items
