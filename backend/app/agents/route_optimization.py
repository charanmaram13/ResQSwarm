"""E. Route Optimisation Agent: OR-Tools routing with simulated road blockage avoidance."""

from __future__ import annotations

from typing import Dict, Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    Coordinates,
    DisasterIntelligenceOutput,
    FleetPlanOutput,
    ResourcePlanOutput,
    RouteOptimizationOutput,
)
from app.optimization.vrp_solver import solve_relief_routes
from app.services.maps_service import MapsService
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class RouteOptimizationAgent(BaseAgent):
    agent_name = AgentName.ROUTE_OPTIMIZATION
    display_name = "Route Optimisation Agent"

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        maps_service: MapsService,
    ) -> None:
        super().__init__(store, ws)
        self.maps_service = maps_service

    async def optimize(
        self,
        intelligence: DisasterIntelligenceOutput,
        resource_plan: ResourcePlanOutput,
        fleet_plan: FleetPlanOutput,
        operation_id: Optional[str] = None,
        recalculated: bool = False,
    ) -> RouteOptimizationOutput:
        active_blockages = [b for b in self.store.road_blockages.values() if b.active]
        await self.emit_activity(
            task=(
                "Recalculating delivery routes around newly reported road blockage(s)"
                if recalculated
                else "Calculating OR-Tools optimal delivery corridors"
            ),
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "assignments_count": len(fleet_plan.assignments),
                "active_blockages": [b.name for b in active_blockages],
                "recalculated": recalculated,
            },
        )

        location_coords: Dict[str, Coordinates] = {
            a.report_id: a.coordinates for a in intelligence.assessments
        }

        route_output = solve_relief_routes(
            allocations=resource_plan.allocations,
            assignments=fleet_plan.assignments,
            warehouses=self.store.warehouses,
            vehicles=self.store.vehicles,
            location_coords=location_coords,
            blockages=active_blockages,
            maps_service=self.maps_service,
            recalculated=recalculated,
        )

        decisions = [
            f"{r.route_id}: {r.vehicle_callsign} -> {r.destination_name} ({r.total_distance_km} km, {r.estimated_duration_min} min)"
            + (f" [DETOUR avoiding {', '.join(r.avoids_blockages)}]" if r.avoids_blockages else "")
            for r in route_output.routes
        ]

        await self.emit_activity(
            task=(
                "Dynamic route recalculation complete"
                if recalculated
                else "Optimal delivery routes computed via Google OR-Tools"
            ),
            status=AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"active_blockages": route_output.active_blockages_considered},
            output_summary={
                "routes_count": len(route_output.routes),
                "total_distance_km": route_output.total_distance_km,
                "total_duration_min": route_output.total_estimated_duration_min,
                "solver_status": route_output.solver_status,
            },
            decisions_made=decisions,
            reasoning=route_output.reasoning,
        )
        return route_output
