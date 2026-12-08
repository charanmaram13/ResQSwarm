"""C. Resource Management Agent: inventory tracking, shortage detection, and allocation."""

from __future__ import annotations

from typing import Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    DisasterIntelligenceOutput,
    ResourcePlanOutput,
)
from app.optimization.allocator import allocate_resources
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class ResourceManagementAgent(BaseAgent):
    agent_name = AgentName.RESOURCE_MANAGEMENT
    display_name = "Resource Management Agent"

    def __init__(self, store: OperationalStore, ws: WebSocketManager) -> None:
        super().__init__(store, ws)

    async def plan_allocations(
        self,
        intelligence: DisasterIntelligenceOutput,
        operation_id: Optional[str] = None,
    ) -> ResourcePlanOutput:
        await self.emit_activity(
            task="Auditing regional warehouse inventory and matching supplies to priority zones",
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "warehouses": len(self.store.warehouses),
                "locations_requested": len(intelligence.assessments),
            },
        )

        # Deterministic allocation avoids over-allocation and AI hallucination of stock
        plan = allocate_resources(intelligence.assessments, self.store.warehouses)

        decisions = [
            f"{alloc.location_name} <- {alloc.warehouse_name}: {sum(alloc.allocated.values()):,} units ({alloc.fulfillment_pct}%)"
            for alloc in plan.allocations
        ]
        if plan.shortages:
            decisions.append(f"Flagged {len(plan.shortages)} shortage item(s) for supplemental procurement")

        await self.emit_activity(
            task="Resource matching and shortage assessment complete",
            status=AgentStatus.WARNING if plan.shortages else AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"assessments_count": len(intelligence.assessments)},
            output_summary={
                "total_units_allocated": plan.total_units_allocated,
                "allocations_count": len(plan.allocations),
                "shortages_count": len(plan.shortages),
            },
            decisions_made=decisions,
            reasoning=plan.reasoning,
        )
        return plan
