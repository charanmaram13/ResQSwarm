"""Weather Intelligence Agent: evaluates rainfall, precipitation forecasts, and rising flood risk."""

from __future__ import annotations

from typing import List, Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    EmergencyReport,
    WeatherAssessment,
    WeatherDataSource,
    WeatherIntelligenceOutput,
    WeatherRiskLevel,
)
from app.services.store import OperationalStore
from app.services.weather_service import WeatherService
from app.services.ws_manager import WebSocketManager

_RISK_ORDER = {
    WeatherRiskLevel.EXTREME: 4,
    WeatherRiskLevel.HIGH: 3,
    WeatherRiskLevel.MODERATE: 2,
    WeatherRiskLevel.LOW: 1,
}


class WeatherIntelligenceAgent(BaseAgent):
    agent_name = AgentName.WEATHER_INTELLIGENCE
    display_name = "Weather Intelligence Agent"

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        weather_service: WeatherService,
    ) -> None:
        super().__init__(store, ws)
        self.weather_service = weather_service

    async def analyze_weather(
        self,
        reports: List[EmergencyReport],
        rainfall_multiplier: float = 1.0,
        operation_id: Optional[str] = None,
    ) -> WeatherIntelligenceOutput:
        await self.emit_activity(
            task=(
                f"Running What-If rainfall surge analysis ({rainfall_multiplier:.2f}x)"
                if rainfall_multiplier > 1.0
                else f"Evaluating rainfall, temperature & 6h precipitation forecasts for {len(reports)} zone(s)"
            ),
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "locations": [r.location_name for r in reports],
                "rainfall_multiplier": rainfall_multiplier,
            },
        )

        assessments: List[WeatherAssessment] = [
            self.weather_service.assess_location_weather(r, rainfall_multiplier=rainfall_multiplier)
            for r in reports
        ]

        highest_risk = (
            max((a.risk_level for a in assessments), key=lambda r: _RISK_ORDER[r])
            if assessments
            else WeatherRiskLevel.LOW
        )
        sources = {a.data_source for a in assessments}
        primary_source = (
            WeatherDataSource.LIVE
            if WeatherDataSource.LIVE in sources
            else WeatherDataSource.CACHED
            if WeatherDataSource.CACHED in sources
            else WeatherDataSource.SIMULATED
        )

        summary = (
            f"Assessed weather across {len(assessments)} zone(s) [source={primary_source.value.upper()}]. "
            f"Peak weather risk: {highest_risk.value.upper()}."
        )

        output = WeatherIntelligenceOutput(
            assessments=assessments,
            highest_risk=highest_risk,
            data_source=primary_source,
            escalated_rainfall_multiplier=rainfall_multiplier,
            summary=summary,
        )

        self.store.weather_output = output
        decisions = [
            f"{a.location_name}: {a.rainfall_mm_hr} mm/hr ({a.forecast_6h_rainfall_mm} mm/6h) -> {a.risk_level.value.upper()} [{a.data_source.value}]"
            for a in assessments
        ]

        await self.emit_activity(
            task="Weather intelligence & risk escalation assessment complete",
            status=AgentStatus.WARNING if highest_risk in (WeatherRiskLevel.EXTREME, WeatherRiskLevel.HIGH) else AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"zones": len(reports), "multiplier": rainfall_multiplier},
            output_summary={
                "highest_risk": highest_risk.value,
                "data_source": primary_source.value,
            },
            decisions_made=decisions,
            reasoning=summary,
        )
        await self.ws.broadcast("weather_update", output.model_dump())
        return output
