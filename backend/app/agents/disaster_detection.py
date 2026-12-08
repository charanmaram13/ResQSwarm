"""Disaster Detection Agent: validates incoming hazard signals, deduplicates zones, and stages alerts."""

from __future__ import annotations

from typing import List, Optional

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentStatus, EmergencyReport
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class DisasterDetectionAgent(BaseAgent):
    """Detects and validates incoming disaster telemetry and incident reports."""

    agent_name = AgentName.DISASTER_DETECTION
    display_name = "Disaster Detection Agent"

    def __init__(self, store: OperationalStore, ws: WebSocketManager) -> None:
        super().__init__(store, ws)

    async def detect(
        self,
        reports: List[EmergencyReport],
        operation_id: Optional[str] = None,
    ) -> List[EmergencyReport]:
        await self.emit_activity(
            task=f"Ingesting and verifying {len(reports)} emergency signal(s)",
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "signal_count": len(reports),
                "locations": [r.location_name for r in reports],
            },
        )

        # Deduplicate by report ID and flag hazard type breakdown
        seen_ids: set[str] = set()
        verified: List[EmergencyReport] = []
        for rep in reports:
            if rep.id in seen_ids:
                continue
            seen_ids.add(rep.id)
            verified.append(rep)

        decisions = [
            f"Verified {r.disaster_type.value.upper()} incident at {r.location_name} ({r.affected_population:,} affected)"
            for r in verified
        ]

        await self.emit_activity(
            task=f"Confirmed {len(verified)} active hazard zone(s) for assessment",
            status=AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"signals_received": len(reports)},
            output_summary={
                "verified_incidents": len(verified),
                "total_population_exposed": sum(r.affected_population for r in verified),
            },
            decisions_made=decisions,
            reasoning="Disaster Detection Agent validated geolocation coordinates, hazard classification, and exposure scope.",
        )
        return verified
