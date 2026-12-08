"""G. Monitoring Agent: tracks active deliveries, detects disruptions, triggers reassessment."""

from __future__ import annotations

from typing import Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    MonitoringAlert,
    OperationStatus,
    ReliefPlan,
    RoadBlockage,
    SeverityLevel,
    VehicleStatus,
    utc_now_iso,
)
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class MonitoringAgent(BaseAgent):
    agent_name = AgentName.MONITORING
    display_name = "Monitoring Agent"

    def __init__(self, store: OperationalStore, ws: WebSocketManager) -> None:
        super().__init__(store, ws)

    async def report_blockage_disruption(
        self,
        blockage: RoadBlockage,
        operation_id: Optional[str] = None,
    ) -> MonitoringAlert:
        alert = MonitoringAlert(
            id=self.store.new_id("ALT"),
            operation_id=operation_id or "GLOBAL",
            severity=SeverityLevel.HIGH,
            title=f"Corridor Disruption: {blockage.name}",
            message=f"Road segment {blockage.from_node} -> {blockage.to_node} blocked: {blockage.reason}. Triggering route reassessment.",
            triggered_reassessment=True,
        )
        self.store.alerts.insert(0, alert)

        await self.emit_activity(
            task=f"Detected corridor blockage at {blockage.name}; triggering Route Optimisation reassessment",
            status=AgentStatus.WARNING,
            operation_id=operation_id,
            input_summary={"blockage_id": blockage.id, "reason": blockage.reason},
            output_summary={"alert_id": alert.id, "triggered_reassessment": True},
            decisions_made=[
                f"Flagged {blockage.name} as impassable",
                "Requested immediate VRP recalculation from Route Optimisation Agent",
            ],
            reasoning=alert.message,
        )
        await self.ws.broadcast("alert", alert.model_dump())
        return alert

    async def advance_delivery_tick(
        self,
        plan: ReliefPlan,
        increment_pct: float = 34.0,
    ) -> bool:
        """
        Advance simulated delivery progress for an approved/in-progress operation.
        Returns True when all deliveries reach 100% completion.
        """
        all_done = True
        updated_items = []

        for item in plan.delivery_schedule:
            if item.progress_pct >= 100.0:
                item.status = "delivered"
                continue
            item.progress_pct = min(100.0, round(item.progress_pct + increment_pct, 1))
            vehicle = self.store.vehicles.get(item.vehicle_id)
            matching_route = next(
                (r for r in plan.route_plan.routes if r.destination_location_id == item.location_id and r.vehicle_id == item.vehicle_id),
                None,
            )

            if item.progress_pct >= 100.0:
                item.status = "delivered"
                if matching_route:
                    matching_route.progress_pct = 100.0
                    matching_route.status = "completed"
                if vehicle:
                    has_remaining_legs = any(
                        other.vehicle_id == item.vehicle_id and other.progress_pct < 100.0
                        for other in plan.delivery_schedule
                    )
                    if not has_remaining_legs:
                        vehicle.status = VehicleStatus.AVAILABLE
                        vehicle.assigned_operation_id = None
                        vehicle.assigned_location_name = None
                        if matching_route and matching_route.waypoints:
                            # Return simulated telemetry to home warehouse on cycle end
                            wh = self.store.warehouses.get(vehicle.home_warehouse_id)
                            if wh:
                                vehicle.current_coordinates = wh.coordinates
            else:
                all_done = False
                item.status = "delivering" if item.progress_pct >= 70.0 else "en_route"
                if matching_route:
                    matching_route.progress_pct = item.progress_pct
                    matching_route.status = item.status
                    # Interpolate vehicle position along route waypoints
                    if vehicle and len(matching_route.waypoints) >= 2:
                        ratio = item.progress_pct / 100.0
                        start = matching_route.waypoints[0].coordinates
                        end = matching_route.waypoints[-1].coordinates
                        vehicle.current_coordinates = vehicle.current_coordinates.model_copy(
                            update={
                                "lat": round(start.lat + (end.lat - start.lat) * ratio, 5),
                                "lng": round(start.lng + (end.lng - start.lng) * ratio, 5),
                            }
                        )
                if vehicle:
                    vehicle.status = (
                        VehicleStatus.DELIVERING if item.progress_pct >= 70.0 else VehicleStatus.EN_ROUTE
                    )

            updated_items.append(f"{item.vehicle_callsign} -> {item.location_name}: {item.progress_pct}%")

        plan.updated_at = utc_now_iso()
        if all_done:
            plan.status = OperationStatus.COMPLETED
            await self.emit_activity(
                task="All relief deliveries confirmed complete; closing active operation",
                status=AgentStatus.COMPLETED,
                operation_id=plan.operation_id,
                output_summary={"deliveries_completed": len(plan.delivery_schedule)},
                decisions_made=["Verified 100% delivery completion", "Returned fleet units to AVAILABLE status"],
                reasoning="Monitoring Agent confirmed all scheduled convoys completed drop-off without unresolved delays.",
            )
        else:
            plan.status = OperationStatus.IN_PROGRESS
            await self.emit_activity(
                task="Monitoring live fleet telemetry and delivery ETA progress",
                status=AgentStatus.WORKING,
                operation_id=plan.operation_id,
                output_summary={"telemetry": updated_items},
                decisions_made=updated_items,
                reasoning="Continuously verifying convoy progress against OR-Tools corridor ETAs.",
            )

        return all_done
