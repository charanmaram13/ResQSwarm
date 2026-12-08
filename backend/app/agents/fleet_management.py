"""D. Fleet Management Agent: vehicle capacity matching, assignment, and status tracking."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    DisasterIntelligenceOutput,
    DisasterType,
    FleetPlanOutput,
    ResourcePlanOutput,
    Vehicle,
    VehicleAssignment,
    VehicleStatus,
)
from app.optimization.vrp_solver import _allocation_load_units
from app.services.maps_service import haversine_km
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class FleetManagementAgent(BaseAgent):
    agent_name = AgentName.FLEET_MANAGEMENT
    display_name = "Fleet Management Agent"

    def __init__(self, store: OperationalStore, ws: WebSocketManager) -> None:
        super().__init__(store, ws)

    async def assign_fleet(
        self,
        intelligence: DisasterIntelligenceOutput,
        resource_plan: ResourcePlanOutput,
        operation_id: Optional[str] = None,
    ) -> FleetPlanOutput:
        available_vehicles = [
            v for v in self.store.vehicles.values() if v.status == VehicleStatus.AVAILABLE
        ]
        await self.emit_activity(
            task=f"Evaluating {len(available_vehicles)} available rescue vehicle(s) for dispatch readiness",
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "available_vehicles": [v.callsign for v in available_vehicles],
                "allocations_to_serve": len(resource_plan.allocations),
            },
        )

        assessment_by_id = {a.report_id: a for a in intelligence.assessments}
        sorted_allocs = sorted(resource_plan.allocations, key=lambda a: a.priority_rank)

        assignments: List[VehicleAssignment] = []
        unassigned: List[str] = []
        capacity_notes: List[str] = []
        used_vehicle_ids: set[str] = set()
        vehicle_loads: Dict[str, int] = {}

        for alloc in sorted_allocs:
            load_units = _allocation_load_units(alloc)
            assessment = assessment_by_id.get(alloc.location_id)
            is_flood = assessment is not None and assessment.disaster_type == DisasterType.FLOOD
            wh = self.store.warehouses.get(alloc.warehouse_id)
            if not wh:
                unassigned.append(alloc.location_name)
                continue

            # Prefer unused available vehicle from the same depot (or closest depot) with sufficient capacity
            candidates = [
                v
                for v in available_vehicles
                if v.id not in used_vehicle_ids and (not is_flood or v.flood_capable)
            ]
            if not candidates:
                # Reuse an already assigned vehicle only if spare capacity allows multi-stop consolidation
                candidates = [
                    v
                    for v in available_vehicles
                    if (vehicle_loads.get(v.id, 0) + load_units <= v.capacity_units)
                ]

            if not candidates:
                unassigned.append(alloc.location_name)
                continue

            # Score candidates by capacity fit, depot match, and distance
            def score_vehicle(v: Vehicle) -> tuple[int, int, float, int]:
                same_depot = 0 if v.home_warehouse_id == alloc.warehouse_id else 1
                fits_capacity = 0 if (vehicle_loads.get(v.id, 0) + load_units <= v.capacity_units) else 1
                dist = haversine_km(v.current_coordinates, wh.coordinates)
                return (fits_capacity, same_depot, dist, -v.capacity_units)

            chosen = min(candidates, key=score_vehicle)
            used_vehicle_ids.add(chosen.id)
            current_load = vehicle_loads.get(chosen.id, 0) + load_units
            vehicle_loads[chosen.id] = current_load
            if current_load > chosen.capacity_units:
                excess = current_load - chosen.capacity_units
                capacity_notes.append(
                    f"{alloc.location_name}: load ({current_load} units) exceeds single-trip capacity of {chosen.callsign} ({chosen.capacity_units} units); {excess} units queued for follow-up sortie"
                )
            effective_load = min(current_load, chosen.capacity_units)

            assignments.append(
                VehicleAssignment(
                    vehicle_id=chosen.id,
                    callsign=chosen.callsign,
                    vehicle_type=chosen.vehicle_type,
                    warehouse_id=alloc.warehouse_id,
                    target_location_id=alloc.location_id,
                    target_location_name=alloc.location_name,
                    assigned_load_units=effective_load,
                    capacity_units=chosen.capacity_units,
                    utilization_pct=round((effective_load / chosen.capacity_units) * 100.0, 1),
                )
            )

        reasoning = (
            f"Assigned {len(assignments)} vehicle leg(s) across {len(used_vehicle_ids)} specialized unit(s), "
            f"prioritizing flood-capable amphibious and relief trucks near source warehouses."
        )
        if capacity_notes:
            reasoning += " Capacity constraints noted: " + "; ".join(capacity_notes) + "."
        if unassigned:
            reasoning += f" Unassigned locations awaiting secondary fleet cycle: {', '.join(unassigned)}."

        output = FleetPlanOutput(
            assignments=assignments,
            unassigned_locations=unassigned,
            available_vehicle_count=len(available_vehicles),
            reasoning=reasoning,
        )

        decisions = [
            f"{a.callsign} ({a.vehicle_type.value}) -> {a.target_location_name} [{a.utilization_pct}% load]"
            for a in assignments
        ]

        await self.emit_activity(
            task="Fleet assignment proposal generated",
            status=AgentStatus.WARNING if unassigned else AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"available_vehicles": len(available_vehicles)},
            output_summary={
                "assignments_count": len(assignments),
                "unassigned_count": len(unassigned),
            },
            decisions_made=decisions,
            reasoning=reasoning,
        )
        return output
