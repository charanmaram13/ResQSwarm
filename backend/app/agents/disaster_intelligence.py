"""B. Disaster Intelligence Agent: analyses reports, severity, urgency, and population needs."""

from __future__ import annotations

import json
from typing import Dict, List, Optional

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentName,
    AgentStatus,
    DisasterIntelligenceItem,
    DisasterIntelligenceOutput,
    DisasterType,
    EmergencyReport,
    ResourceType,
    SeverityLevel,
)
from app.services.gemini_service import GeminiService
from app.services.store import OperationalStore
from app.services.ws_manager import WebSocketManager


SEVERITY_KEYWORDS = {
    SeverityLevel.CRITICAL: ["submerged", "trapped", "hospital", "collapse", "critical", "cut off", "dam", "rapidly rising"],
    SeverityLevel.HIGH: ["severe", "flooded", "evacuation", "isolated", "power outage", "stranded", "urgent"],
    SeverityLevel.MODERATE: ["waterlogging", "rising", "disrupted", "shelter", "moderate"],
}


def _score_report_deterministically(report: EmergencyReport) -> tuple[SeverityLevel, int]:
    desc_lower = report.description.lower()
    score = 35

    if report.affected_population >= 5000:
        score += 30
    elif report.affected_population >= 2000:
        score += 22
    elif report.affected_population >= 500:
        score += 12
    else:
        score += 6

    if report.disaster_type in (DisasterType.FLOOD, DisasterType.EARTHQUAKE, DisasterType.CYCLONE):
        score += 10

    if any(kw in desc_lower for kw in SEVERITY_KEYWORDS[SeverityLevel.CRITICAL]):
        score += 22
    elif any(kw in desc_lower for kw in SEVERITY_KEYWORDS[SeverityLevel.HIGH]):
        score += 14
    elif any(kw in desc_lower for kw in SEVERITY_KEYWORDS[SeverityLevel.MODERATE]):
        score += 7

    if report.vulnerable_groups:
        score += min(10, len(report.vulnerable_groups) * 4)

    urgency = max(15, min(99, score))
    if report.severity is not None:
        severity = report.severity
        min_for_sev = {
            SeverityLevel.CRITICAL: 85,
            SeverityLevel.HIGH: 68,
            SeverityLevel.MODERATE: 48,
            SeverityLevel.LOW: 20,
        }[severity]
        urgency = max(urgency, min_for_sev)
        if severity == SeverityLevel.LOW:
            urgency = min(urgency, 40)
        elif severity == SeverityLevel.MODERATE:
            urgency = min(urgency, 60)
    elif urgency >= 80:
        severity = SeverityLevel.CRITICAL
    elif urgency >= 62:
        severity = SeverityLevel.HIGH
    elif urgency >= 42:
        severity = SeverityLevel.MODERATE
    else:
        severity = SeverityLevel.LOW

    return severity, urgency


def _estimate_resources(report: EmergencyReport, severity: SeverityLevel) -> Dict[ResourceType, int]:
    pop = report.affected_population
    multiplier = {
        SeverityLevel.CRITICAL: 1.25,
        SeverityLevel.HIGH: 1.0,
        SeverityLevel.MODERATE: 0.75,
        SeverityLevel.LOW: 0.5,
    }[severity]

    water = max(300, int(round(pop * 2.2 * multiplier)))
    food = max(100, int(round(pop * 0.55 * multiplier)))
    medical = max(40, int(round(pop * 0.14 * multiplier)))
    blankets = max(80, int(round(pop * 0.42 * multiplier)))
    rescue = max(12, int(round((pop / 120.0) * multiplier)))
    if report.disaster_type == DisasterType.FLOOD:
        rescue = int(round(rescue * 1.3))

    return {
        ResourceType.WATER_LITERS: water,
        ResourceType.FOOD_KITS: food,
        ResourceType.MEDICAL_KITS: medical,
        ResourceType.BLANKETS: blankets,
        ResourceType.RESCUE_EQUIPMENT: rescue,
    }


class DisasterIntelligenceAgent(BaseAgent):
    agent_name = AgentName.DISASTER_INTELLIGENCE
    display_name = "Disaster Intelligence Agent"

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        gemini: GeminiService,
    ) -> None:
        super().__init__(store, ws)
        self.gemini = gemini

    async def analyze(
        self,
        reports: List[EmergencyReport],
        operation_id: Optional[str] = None,
    ) -> DisasterIntelligenceOutput:
        await self.emit_activity(
            task=f"Analyzing {len(reports)} incoming emergency report(s) for severity & vulnerability",
            status=AgentStatus.WORKING,
            operation_id=operation_id,
            input_summary={
                "report_count": len(reports),
                "locations": [r.location_name for r in reports],
            },
        )

        def deterministic_fallback() -> DisasterIntelligenceOutput:
            preliminary = []
            for r in reports:
                sev, urgency = _score_report_deterministically(r)
                req = _estimate_resources(r, sev)
                vuln_ratio = 0.28 if r.vulnerable_groups else 0.18
                vuln_count = max(10, int(round(r.affected_population * vuln_ratio)))
                risks = [
                    f"Acute {r.disaster_type.value} exposure across {r.location_name}",
                    "Supply corridor disruption risk" if sev in (SeverityLevel.CRITICAL, SeverityLevel.HIGH) else "Localized access delays",
                ]
                if r.vulnerable_groups:
                    risks.append(f"Vulnerable groups impacted: {', '.join(r.vulnerable_groups)}")

                preliminary.append(
                    {
                        "report": r,
                        "severity": sev,
                        "urgency": urgency,
                        "vuln_count": vuln_count,
                        "req": req,
                        "risks": risks,
                    }
                )

            preliminary.sort(key=lambda x: (-x["urgency"], -x["report"].affected_population))
            assessments: List[DisasterIntelligenceItem] = []
            for rank, item in enumerate(preliminary, start=1):
                r = item["report"]
                assessments.append(
                    DisasterIntelligenceItem(
                        report_id=r.id,
                        location_name=r.location_name,
                        coordinates=r.coordinates,
                        disaster_type=r.disaster_type,
                        severity=item["severity"],
                        urgency_score=item["urgency"],
                        affected_population=r.affected_population,
                        estimated_vulnerable_population=item["vuln_count"],
                        vulnerable_groups=r.vulnerable_groups or ["elderly", "children"],
                        priority_rank=rank,
                        required_resources=item["req"],
                        key_risks=item["risks"],
                        reasoning=(
                            f"Ranked #{rank} ({item['severity'].value.upper()}, urgency {item['urgency']}/100) "
                            f"based on {r.affected_population:,} affected residents and hazard indicators."
                        ),
                        ai_provider="simulated-deterministic",
                    )
                )

            sev_rank = {
                SeverityLevel.CRITICAL: 4,
                SeverityLevel.HIGH: 3,
                SeverityLevel.MODERATE: 2,
                SeverityLevel.LOW: 1,
            }
            highest = max((a.severity for a in assessments), key=lambda s: sev_rank[s])
            total_pop = sum(a.affected_population for a in assessments)
            return DisasterIntelligenceOutput(
                assessments=assessments,
                total_affected_population=total_pop,
                highest_severity=highest,
                summary=(
                    f"Assessed {len(assessments)} disaster zone(s) affecting {total_pop:,} people. "
                    f"Top priority: {assessments[0].location_name} ({assessments[0].severity.value.upper()})."
                ),
                ai_provider="simulated-deterministic",
            )

        prompt = (
            "Analyze these emergency reports and return structured DisasterIntelligenceOutput JSON. "
            "Preserve exact report_id, location_name, and coordinates for each report. "
            "Assign priority_rank starting at 1 (most urgent).\n"
            f"{json.dumps([r.model_dump() for r in reports])}"
        )

        output, provider = self.gemini.generate_structured(
            prompt=prompt,
            response_model=DisasterIntelligenceOutput,
            fallback_factory=deterministic_fallback,
        )

        # Validate semantic completeness when an external provider returns output
        expected_ids = {r.id for r in reports}
        returned_ids = {a.report_id for a in output.assessments}
        if not output.assessments or not expected_ids.issubset(returned_ids):
            output = deterministic_fallback()
            provider = "simulated-deterministic"

        # Validate & update reports with computed severity/urgency
        output.ai_provider = provider
        report_map = {r.id: r for r in reports}
        for item in output.assessments:
            item.ai_provider = provider
            if item.report_id in report_map:
                rep = report_map[item.report_id]
                rep.severity = item.severity
                rep.urgency_score = item.urgency_score
                rep.status = "analyzed"

        decisions = [
            f"Priority #{a.priority_rank}: {a.location_name} -> {a.severity.value.upper()} (urgency {a.urgency_score}/100)"
            for a in output.assessments
        ]

        await self.emit_activity(
            task="Disaster intelligence extraction complete",
            status=AgentStatus.COMPLETED,
            operation_id=operation_id,
            input_summary={"reports_analyzed": len(reports)},
            output_summary={
                "highest_severity": output.highest_severity.value,
                "total_affected_population": output.total_affected_population,
                "ai_provider": provider,
            },
            decisions_made=decisions,
            reasoning=output.summary,
        )
        return output
