"""F. Relief Coordination Agent: synthesizes unified plan requiring human approval."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    DeliveryScheduleItem,
    DisasterIntelligenceOutput,
    FleetPlanOutput,
    OperationStatus,
    ReliefPlan,
    ResourcePlanOutput,
    ResourceType,
    RouteOptimizationOutput,
)
from app.services.gemini_service import GeminiService
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class ReliefCoordinationAgent(BaseAgent):
    agent_name = AgentName.RELIEF_COORDINATION
    display_name = "Relief Coordination Agent"

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        gemini: GeminiService,
    ) -> None:
        super().__init__(store, ws)
        self.gemini = gemini

    async def build_relief_plan(
        self,
        operation_id: str,
        title: str,
        report_ids: List[str],
        intelligence: DisasterIntelligenceOutput,
        resource_plan: ResourcePlanOutput,
        fleet_plan: FleetPlanOutput,
        route_plan: RouteOptimizationOutput,
        existing_plan: Optional[ReliefPlan] = None,
    ) -> ReliefPlan:
        await self.emit_activity(
            task="Synthesizing coordinated relief plan and delivery schedule for human approval",
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "locations": len(intelligence.assessments),
                "routes": len(route_plan.routes),
                "total_units": resource_plan.total_units_allocated,
            },
        )

        # Match each optimized route leg with its allocation resources
        alloc_map: Dict[tuple[str, str], Dict[ResourceType, int]] = {}
        for alloc in resource_plan.allocations:
            alloc_map[(alloc.location_id, alloc.warehouse_id)] = alloc.allocated

        existing_by_loc = (
            {item.location_id: item for item in existing_plan.delivery_schedule}
            if existing_plan
            else {}
        )

        schedule: List[DeliveryScheduleItem] = []
        for idx, route in enumerate(route_plan.routes, start=1):
            resources = alloc_map.get(
                (route.destination_location_id, route.origin_warehouse_id)
            )
            if resources is None:
                # Fallback to first allocation for that destination
                for alloc in resource_plan.allocations:
                    if alloc.location_id == route.destination_location_id:
                        resources = alloc.allocated
                        break
            prev_item = existing_by_loc.get(route.destination_location_id)
            item_progress = prev_item.progress_pct if prev_item else 0.0
            if not existing_plan or existing_plan.status == OperationStatus.AWAITING_APPROVAL:
                item_status = "pending_approval"
            elif prev_item and prev_item.status in ("en_route", "delivering", "delivered", "cancelled"):
                item_status = prev_item.status
            else:
                item_status = "rerouted"
            schedule.append(
                DeliveryScheduleItem(
                    delivery_id=f"DEL-{idx:03d}",
                    location_id=route.destination_location_id,
                    location_name=route.destination_name,
                    vehicle_id=route.vehicle_id,
                    vehicle_callsign=route.vehicle_callsign,
                    warehouse_name=route.origin_name,
                    resources=resources or {},
                    eta_minutes=route.estimated_duration_min,
                    distance_km=route.total_distance_km,
                    priority_rank=route.priority_rank,
                    status=item_status,
                    progress_pct=item_progress,
                )
            )

        top_zone = intelligence.assessments[0].location_name if intelligence.assessments else "Affected Zone"
        fallback_explanation = (
            f"Coordinated plan addresses {len(intelligence.assessments)} affected location(s) "
            f"impacting {intelligence.total_affected_population:,} residents, prioritizing {top_zone} "
            f"({intelligence.highest_severity.value.upper()}). "
            f"Allocated {resource_plan.total_units_allocated:,} relief units across {len(schedule)} "
            f"optimized delivery leg(s) totaling {route_plan.total_distance_km} km. "
            + (
                f"Routes automatically detoured around: {', '.join(route_plan.active_blockages_considered)}. "
                if route_plan.active_blockages_considered
                else ""
            )
            + "Human supervisor approval is mandatory before vehicle dispatch."
        )

        explanation, _ = self.gemini.summarize_plan(
            {
                "title": title,
                "highest_severity": intelligence.highest_severity.value,
                "affected_population": intelligence.total_affected_population,
                "units_allocated": resource_plan.total_units_allocated,
                "routes_count": len(schedule),
                "total_distance_km": route_plan.total_distance_km,
                "avoided_blockages": route_plan.active_blockages_considered,
            },
            fallback_explanation,
        )

        status = existing_plan.status if existing_plan else OperationStatus.AWAITING_APPROVAL

        plan = ReliefPlan(
            operation_id=operation_id,
            title=title,
            status=status,
            report_ids=report_ids,
            intelligence=intelligence,
            resource_plan=resource_plan,
            fleet_plan=fleet_plan,
            route_plan=route_plan,
            delivery_schedule=schedule,
            explanation=explanation,
            requires_human_approval=True,
            approved_by=existing_plan.approved_by if existing_plan else None,
            approved_at=existing_plan.approved_at if existing_plan else None,
            rejection_reason=existing_plan.rejection_reason if existing_plan else None,
            is_simulated=True,
        )

        decisions = [
            f"Generated {len(schedule)} sequenced delivery schedule item(s)",
            "Enforced human-in-the-loop safety gate before physical dispatch",
        ]
        if route_plan.active_blockages_considered:
            decisions.append(
                f"Embedded bypass corridors avoiding {', '.join(route_plan.active_blockages_considered)}"
            )

        await self.emit_activity(
            task="Coordinated relief plan staged for Human Approval Centre",
            status=AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"delivery_legs": len(schedule)},
            output_summary={
                "status": plan.status.value,
                "requires_human_approval": plan.requires_human_approval,
                "total_distance_km": route_plan.total_distance_km,
            },
            decisions_made=decisions,
            reasoning=explanation,
        )
        return plan
