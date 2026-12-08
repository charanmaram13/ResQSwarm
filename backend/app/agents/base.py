"""Base agent class with structured activity logging and real-time WebSocket broadcast."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.models.schemas import AgentActivityEvent, AgentName, AgentStatus
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


class BaseAgent:
    """Common structured communication and audit-logging foundation for all swarm agents."""

    agent_name: AgentName
    display_name: str

    def __init__(self, store: OperationalStore, ws: WebSocketManager) -> None:
        self.store = store
        self.ws = ws

    async def emit_activity(
        self,
        task: str,
        status: AgentStatus,
        operation_id: Optional[str] = None,
        input_summary: Optional[Dict[str, Any]] = None,
        output_summary: Optional[Dict[str, Any]] = None,
        decisions_made: Optional[List[str]] = None,
        reasoning: str = "",
    ) -> AgentActivityEvent:
        event = AgentActivityEvent(
            id=self.store.new_id("ACT"),
            operation_id=operation_id,
            agent_name=self.agent_name,
            display_name=self.display_name,
            task=task,
            status=status,
            input_summary=input_summary or {},
            output_summary=output_summary or {},
            decisions_made=decisions_made or [],
            reasoning=reasoning,
        )
        self.store.agent_activities.append(event)
        # Keep bounded log size while preserving latest events
        if len(self.store.agent_activities) > 300:
            self.store.agent_activities = self.store.agent_activities[-300:]

        await self.ws.broadcast("agent_activity", event.model_dump())
        return event
