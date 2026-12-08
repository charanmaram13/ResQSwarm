"""Guided 7-Stage Hackathon Demo Mode & What-If Flood Escalation Engine."""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, List, Optional

from app.agents.command_orchestrator import CommandOrchestratorAgent
from app.models.schemas import (
    AgentStatus,
    Coordinates,
    DemoPresentationStatus,
    EmergencyReport,
    OperationStatus,
    ReliefPlan,
    RoadBlockage,
    SeverityLevel,
    WeatherRiskLevel,
    WhatIfDeltaItem,
    WhatIfResult,
)
from app.services.store import OperationalStore, build_demo_stages
from app.services.ws_manager import WebSocketManager
from app.simulation.flood_scenario import FloodSimulationRunner, build_flood_scenario_reports

logger = logging.getLogger(__name__)

_STAGE_META: Dict[int, tuple[str, str, str]] = {
    1: (
        "DISASTER_DETECTED",
        "Stage 1 — Disaster Detected",
        "Simulated flood emergency detected across 3 vulnerable urban/riverfront locations and plotted on the tactical map.",
    ),
    2: (
        "WEATHER_INTELLIGENCE",
        "Stage 2 — Weather Intelligence",
        "Weather Intelligence Agent retrieved rainfall intensity, temperature & 6h precipitation forecasts with risk escalation rationale.",
    ),
    3: (
        "AI_AGENT_ACTIVATION",
        "Stage 3 — AI Agent Activation",
        "Command Orchestrator activated all 7 specialized AI & optimization agents exchanging structured JSON outputs.",
    ),
    4: (
        "RESOURCE_ALLOCATION",
        "Stage 4 — Emergency Resource Allocation",
        "Resource Management Agent matched regional depot stock by urgency priority, detected shortfalls, and enforced zero over-allocation.",
    ),
    5: (
        "ROUTE_OPTIMISATION",
        "Stage 5 — Dynamic Route Optimisation",
        "OR-Tools computed optimal vehicle routes, then detected a simulated flooded bridge closure and recalculated bypass corridors.",
    ),
    6: (
        "RESPONSE_PLAN",
        "Stage 6 — Coordinated Response Plan",
        "Relief Coordination Agent assembled the unified plan, vehicle schedule, and factual AI decision explanations.",
    ),
    7: (
        "HUMAN_APPROVAL",
        "Stage 7 — Human Approval & Dispatch",
        "Plan staged in Human Approval Centre. Click Approve & Dispatch to authorize vehicles, watch live telemetry, and view Final Impact.",
    ),
}


class HackathonDemoController:
    """Controls the 7-stage guided hackathon presentation and What-If escalation scenario."""

    def __init__(
        self,
        store: OperationalStore,
        ws: WebSocketManager,
        orchestrator: CommandOrchestratorAgent,
        flood_runner: FloodSimulationRunner,
    ) -> None:
        self.store = store
        self.ws = ws
        self.orchestrator = orchestrator
        self.flood_runner = flood_runner
        self._lock = asyncio.Lock()
        self._auto_task: Optional[asyncio.Task] = None
        self._executed_stages: set[int] = set()
        self._highest_stage_reached: int = 0
        self._staged_operation_id: Optional[str] = None
        # Hold intermediate artifacts across stages 1-6 so agents never run redundantly
        self._staged_intel = None
        self._staged_resources = None
        self._staged_fleet = None
        self._staged_routes = None

    async def _broadcast_demo(self) -> None:
        await self.ws.broadcast("demo_status", self.store.demo_status.model_dump())

    def _set_stage_view(self, stage: int, active: bool = True, paused: Optional[bool] = None) -> None:
        code, title, desc = _STAGE_META.get(
            stage,
            (
                "IDLE",
                "Ready to Launch Hackathon Demo",
                "Click START HACKATHON DEMO to begin the guided 7-stage walkthrough.",
            ),
        )
        cur = self.store.demo_status
        self.store.demo_status = DemoPresentationStatus(
            active=active,
            paused=cur.paused if paused is None else paused,
            current_stage=stage,
            total_stages=7,
            stage_code=code,
            stage_title=title,
            stage_description=desc,
            auto_advance=cur.auto_advance,
            operation_id=self._staged_operation_id or cur.operation_id,
            what_if_active=cur.what_if_active,
            rainfall_multiplier=cur.rainfall_multiplier,
            stages=build_demo_stages(self._highest_stage_reached),
        )

    def _cancel_auto_task(self) -> None:
        if self._auto_task and not self._auto_task.done():
            self._auto_task.cancel()
        self._auto_task = None

    async def start_demo(self, auto_advance: bool = True, step_delay: float = 2.2) -> DemoPresentationStatus:
        """Reset state cleanly and launch Stage 1, auto-advancing through Stage 7."""
        self._cancel_auto_task()
        await self.reset_demo(broadcast=False)

        self.store.demo_status.auto_advance = auto_advance
        await self._execute_stage(1)
        await self._broadcast_demo()

        if auto_advance:
            self._auto_task = asyncio.create_task(self._run_auto_loop(step_delay))

        return self.store.demo_status

    async def _run_auto_loop(self, step_delay: float) -> None:
        try:
            while self.store.demo_status.active:
                if self.store.demo_status.paused:
                    await asyncio.sleep(0.25)
                    continue
                cur = self.store.demo_status.current_stage
                if cur >= 7:
                    break
                await asyncio.sleep(step_delay)
                if not self.store.demo_status.active or self.store.demo_status.paused:
                    continue
                next_s = self.store.demo_status.current_stage + 1
                if next_s <= 7:
                    await self._execute_stage(next_s)
                    await self._broadcast_demo()
        except asyncio.CancelledError:
            logger.info("Guided demo auto-advance paused/cancelled")
        except Exception as exc:
            logger.exception("Guided demo auto-advance failed: %s", exc)
            self.store.demo_status.active = False
            self.store.demo_status.paused = False
            await self._broadcast_demo()

    async def pause_demo(self) -> DemoPresentationStatus:
        self.store.demo_status.paused = True
        await self._broadcast_demo()
        return self.store.demo_status

    async def resume_demo(self, step_delay: float = 2.0) -> DemoPresentationStatus:
        if not self.store.demo_status.active:
            return await self.start_demo(auto_advance=True, step_delay=step_delay)
        self.store.demo_status.paused = False
        await self._broadcast_demo()
        if self._auto_task is None or self._auto_task.done():
            self._auto_task = asyncio.create_task(self._run_auto_loop(step_delay))
        return self.store.demo_status

    async def next_stage(self) -> DemoPresentationStatus:
        if not self.store.demo_status.active:
            return await self.start_demo(auto_advance=False)
        target = min(7, self.store.demo_status.current_stage + 1)
        await self._execute_stage(target)
        await self._broadcast_demo()
        return self.store.demo_status

    async def previous_stage(self) -> DemoPresentationStatus:
        if not self.store.demo_status.active:
            return self.store.demo_status
        # Pause auto-advance when presenter steps back manually
        self.store.demo_status.paused = True
        target = max(1, self.store.demo_status.current_stage - 1)
        self._set_stage_view(target, active=True, paused=True)
        await self._broadcast_demo()
        return self.store.demo_status

    async def reset_demo(self, broadcast: bool = True) -> DemoPresentationStatus:
        self._cancel_auto_task()
        self.flood_runner.cancel_all()
        async with self._lock:
            self.store.reset_for_simulation()
            self._executed_stages.clear()
            self._highest_stage_reached = 0
            self._staged_operation_id = None
            self._staged_intel = None
            self._staged_resources = None
            self._staged_fleet = None
            self._staged_routes = None
            self.store.demo_status = DemoPresentationStatus(
                active=False,
                paused=False,
                current_stage=0,
                stages=build_demo_stages(0),
            )
        if broadcast:
            await self._broadcast_demo()
            await self.ws.broadcast("state_update", {"event": "demo_reset"})
        return self.store.demo_status

    async def _execute_stage(self, stage: int) -> None:
        async with self._lock:
            # Never re-execute an already-completed stage; only update view focus
            if stage in self._executed_stages:
                self._set_stage_view(stage, active=True)
                return

            # Ensure prior prerequisite stages ran if user jumped ahead
            for prereq in range(1, stage):
                if prereq not in self._executed_stages:
                    await self._run_stage_logic(prereq)
                    self._executed_stages.add(prereq)
                    self._highest_stage_reached = max(self._highest_stage_reached, prereq)

            await self._run_stage_logic(stage)
            self._executed_stages.add(stage)
            self._highest_stage_reached = max(self._highest_stage_reached, stage)
            self._set_stage_view(stage, active=True)
            await self.ws.broadcast("state_update", {"event": f"demo_stage_{stage}"})

    async def _run_stage_logic(self, stage: int) -> None:
        if stage == 1:
            # STAGE 1 – DISASTER DETECTED
            self._staged_operation_id = self.store.new_id("OP")
            created_reports: List[EmergencyReport] = []
            for req in build_flood_scenario_reports():
                rep = EmergencyReport(id=self.store.new_id("REP"), **req.model_dump())
                # Assign initial preliminary severity for immediate map rendering
                rep.severity = SeverityLevel.CRITICAL if rep.affected_population >= 5000 else SeverityLevel.HIGH
                rep.urgency_score = 92 if rep.severity == SeverityLevel.CRITICAL else 76
                self.store.reports[rep.id] = rep
                created_reports.append(rep)
            await self.orchestrator.detection_agent.detect(
                created_reports, operation_id=self._staged_operation_id
            )

        elif stage == 2:
            # STAGE 2 – WEATHER INTELLIGENCE
            reports = list(self.store.reports.values())
            await self.orchestrator.weather_agent.analyze_weather(
                reports,
                rainfall_multiplier=1.0,
                operation_id=self._staged_operation_id,
            )

        elif stage == 3:
            # STAGE 3 – AI AGENT ACTIVATION (Orchestrator + Disaster Intelligence)
            reports = list(self.store.reports.values())
            await self.orchestrator.emit_activity(
                task="Command Orchestrator activated all 7 specialized swarm agents",
                status=AgentStatus.WORKING,
                operation_id=self._staged_operation_id,
                input_summary={"reports": len(reports), "weather_integrated": True},
                decisions_made=["Initiated structured JSON pipeline across Intelligence, Resource, Fleet, Route & Relief agents"],
                reasoning="Unified swarm coordination minimizes triage latency across 3 simultaneous flood zones.",
            )
            self._staged_intel = await self.orchestrator.intelligence_agent.analyze(
                reports, operation_id=self._staged_operation_id
            )

        elif stage == 4:
            # STAGE 4 – EMERGENCY RESOURCE ALLOCATION
            if self._staged_intel is None:
                self._staged_intel = await self.orchestrator.intelligence_agent.analyze(
                    list(self.store.reports.values()), operation_id=self._staged_operation_id
                )
            self._staged_resources = await self.orchestrator.resource_agent.plan_allocations(
                self._staged_intel, operation_id=self._staged_operation_id
            )

        elif stage == 5:
            # STAGE 5 – DYNAMIC ROUTE OPTIMISATION (Fleet + Initial Routes + Road Closure + Detour)
            self._staged_fleet = await self.orchestrator.fleet_agent.assign_fleet(
                self._staged_intel, self._staged_resources, operation_id=self._staged_operation_id
            )
            await self.orchestrator.route_agent.optimize(
                self._staged_intel,
                self._staged_resources,
                self._staged_fleet,
                operation_id=self._staged_operation_id,
                recalculated=False,
            )
            velachery_rep = next(
                (r for r in self.store.reports.values() if "Velachery" in r.location_name),
                next(iter(self.store.reports.values())),
            )
            blockage = RoadBlockage(
                id=self.store.new_id("BLK"),
                name="Guindy–Velachery Arterial (Submerged Bridge)",
                from_node="wh-central",
                to_node=velachery_rep.id,
                coordinates=Coordinates(lat=12.9942, lng=80.2194),
                reason="Simulated 1.4m floodwater inundation and collapsed retaining wall",
                active=True,
                is_simulated=True,
            )
            self.store.road_blockages[blockage.id] = blockage
            await self.orchestrator.monitoring_agent.report_blockage_disruption(
                blockage, operation_id=self._staged_operation_id
            )
            self._staged_routes = await self.orchestrator.route_agent.optimize(
                self._staged_intel,
                self._staged_resources,
                self._staged_fleet,
                operation_id=self._staged_operation_id,
                recalculated=True,
            )

        elif stage == 6:
            # STAGE 6 – RESPONSE PLAN
            op_id = self._staged_operation_id or self.store.new_id("OP")
            self._staged_operation_id = op_id
            plan = await self.orchestrator.relief_agent.build_relief_plan(
                operation_id=op_id,
                title="SIMULATED: Metro Basin Severe Flood Relief Operation",
                report_ids=list(self.store.reports.keys()),
                intelligence=self._staged_intel,
                resource_plan=self._staged_resources,
                fleet_plan=self._staged_fleet,
                route_plan=self._staged_routes,
            )
            self.store.operations[op_id] = plan
            self.orchestrator.refresh_decision_explanations(plan, self.store.weather_output)
            self.orchestrator.firebase.persist_operation("operations", op_id, plan.model_dump())

        elif stage == 7:
            # STAGE 7 – HUMAN APPROVAL AND DISPATCH (Ready for supervisor decision)
            await self.orchestrator.emit_activity(
                task="Coordinated relief plan awaiting Human Supervisor approval before dispatch",
                status=AgentStatus.COMPLETED,
                operation_id=self._staged_operation_id,
                output_summary={"gate": "human_approval_required", "operation_id": self._staged_operation_id},
                decisions_made=["Locked physical dispatch behind human authorization control"],
                reasoning="Operator approval commits inventory and launches real-time convoy telemetry.",
            )

    async def trigger_what_if_flood_worsens(self) -> WhatIfResult:
        """
        WHAT IF THE FLOOD GETS WORSE?
        Deterministically escalates simulated rainfall (+65%), upgrades zone risk levels,
        activates Weather & Disaster Intelligence, recalculates resources & OR-Tools routes,
        and produces a clear Before-vs-After comparison.
        """
        async with self._lock:
            # Ensure a baseline scenario exists if user clicks What-If directly
            if not self.store.reports or not self.store.operations:
                for req in build_flood_scenario_reports():
                    rep = EmergencyReport(id=self.store.new_id("REP"), **req.model_dump())
                    self.store.reports[rep.id] = rep
                baseline_plan = await self.orchestrator.orchestrate_response(
                    list(self.store.reports.values()),
                    title="SIMULATED: Baseline Metro Flood Relief Operation",
                )
                self._staged_operation_id = baseline_plan.operation_id

            latest_op: ReliefPlan = list(self.store.operations.values())[-1]
            before_weather = self.store.weather_output
            before_peak_rain = (
                max((w.rainfall_mm_hr for w in before_weather.assessments), default=54.0)
                if before_weather
                else 54.0
            )
            before_risk = before_weather.highest_risk.value if before_weather else "high"
            before_pop = latest_op.intelligence.total_affected_population
            before_requested = sum(
                sum(a.required_resources.values()) for a in latest_op.intelligence.assessments
            )
            before_allocated = latest_op.resource_plan.total_units_allocated
            before_shortages = len(latest_op.resource_plan.shortages)
            before_distance = latest_op.route_plan.total_distance_km
            before_blockages = len([b for b in self.store.road_blockages.values() if b.active])

            # 1. Escalate deterministic flood conditions (simulated +65% rainfall surge)
            multiplier = 1.65
            reports = list(self.store.reports.values())
            for rep in reports:
                if "mudichur" in rep.location_name.lower():
                    rep.affected_population = max(rep.affected_population, 5100)
                    if "critical" not in rep.description.lower():
                        rep.description = (
                            "CRITICAL ESCALATION: Embankment breach submerged ground shelters; "
                            + rep.description
                        )
                elif "velachery" in rep.location_name.lower():
                    rep.affected_population = max(rep.affected_population, 6800)
                elif "harbour" in rep.location_name.lower():
                    rep.affected_population = max(rep.affected_population, 2650)

            # Add secondary simulated road blockage along Mudichur-Tambaram corridor
            mudichur_rep = next(
                (r for r in reports if "Mudichur" in r.location_name),
                reports[-1],
            )
            secondary_blk_name = "Tambaram–Mudichur Feeder Bridge (Overflow Closure)"
            if not any(b.name == secondary_blk_name for b in self.store.road_blockages.values()):
                blk = RoadBlockage(
                    id=self.store.new_id("BLK"),
                    name=secondary_blk_name,
                    from_node="wh-south",
                    to_node=mudichur_rep.id,
                    coordinates=Coordinates(lat=12.9185, lng=80.0840),
                    reason="[WHAT-IF SIMULATION] Secondary flash surge overtopped feeder bridge",
                    active=True,
                    is_simulated=True,
                )
                self.store.road_blockages[blk.id] = blk
                await self.orchestrator.monitoring_agent.report_blockage_disruption(
                    blk, operation_id=latest_op.operation_id
                )

            # 2. Re-activate Weather Intelligence Agent with escalated rainfall
            escalated_weather = await self.orchestrator.weather_agent.analyze_weather(
                reports,
                rainfall_multiplier=multiplier,
                operation_id=latest_op.operation_id,
            )

            # 3. Reassess disaster priorities, resources, fleet, and OR-Tools routes
            new_intel = await self.orchestrator.intelligence_agent.analyze(
                reports, operation_id=latest_op.operation_id
            )
            new_resources = await self.orchestrator.resource_agent.plan_allocations(
                new_intel, operation_id=latest_op.operation_id
            )
            new_fleet = await self.orchestrator.fleet_agent.assign_fleet(
                new_intel, new_resources, operation_id=latest_op.operation_id
            )
            new_routes = await self.orchestrator.route_agent.optimize(
                new_intel,
                new_resources,
                new_fleet,
                operation_id=latest_op.operation_id,
                recalculated=True,
            )

            updated_plan = await self.orchestrator.relief_agent.build_relief_plan(
                operation_id=latest_op.operation_id,
                title="SIMULATED WHAT-IF: Escalated Extreme Flood Relief Plan",
                report_ids=[r.id for r in reports],
                intelligence=new_intel,
                resource_plan=new_resources,
                fleet_plan=new_fleet,
                route_plan=new_routes,
                existing_plan=None,  # Re-stage for mandatory human approval after major escalation
            )
            updated_plan.status = OperationStatus.AWAITING_APPROVAL
            self.store.operations[updated_plan.operation_id] = updated_plan
            self._staged_operation_id = updated_plan.operation_id
            self.orchestrator.refresh_decision_explanations(updated_plan, escalated_weather)
            self.orchestrator.firebase.persist_operation(
                "operations", updated_plan.operation_id, updated_plan.model_dump()
            )

            after_peak_rain = max(
                (w.rainfall_mm_hr for w in escalated_weather.assessments), default=89.1
            )
            after_requested = sum(
                sum(a.required_resources.values()) for a in new_intel.assessments
            )
            after_blockages = len([b for b in self.store.road_blockages.values() if b.active])

            changes: List[WhatIfDeltaItem] = [
                WhatIfDeltaItem(
                    metric="Simulated Peak Rainfall",
                    before=f"{before_peak_rain:.1f} mm/hr ({before_risk.upper()})",
                    after=f"{after_peak_rain:.1f} mm/hr ({escalated_weather.highest_risk.value.upper()})",
                    reason="Applied +65% simulated cloudburst stress multiplier across flood basins.",
                ),
                WhatIfDeltaItem(
                    metric="Impacted Population & Severity",
                    before=f"{before_pop:,} residents",
                    after=f"{new_intel.total_affected_population:,} residents ({new_intel.highest_severity.value.upper()})",
                    reason="Mudichur embankment breach & Velachery surge expanded inundation perimeter.",
                ),
                WhatIfDeltaItem(
                    metric="Resource Demand vs Allocation",
                    before=f"{before_allocated:,} / {before_requested:,} units ({before_shortages} shortfalls)",
                    after=f"{new_resources.total_units_allocated:,} / {after_requested:,} units ({len(new_resources.shortages)} shortfalls)",
                    reason="Resource Management Agent re-allocated regional stock in priority order with zero over-allocation.",
                ),
                WhatIfDeltaItem(
                    metric="Active Closures & OR-Tools Distance",
                    before=f"{before_blockages} closure(s) · {before_distance} km",
                    after=f"{after_blockages} closure(s) · {new_routes.total_distance_km} km",
                    reason="Added secondary Tambaram–Mudichur closure; OR-Tools recalculated safe bypass routes.",
                ),
            ]

            result = WhatIfResult(
                scenario_name="WHAT IF THE FLOOD GETS WORSE? (+65% Simulated Rainfall Surge)",
                rainfall_multiplier=multiplier,
                summary=(
                    f"Simulated extreme rainfall surge escalated peak intensity to {after_peak_rain:.1f} mm/hr, "
                    f"increased affected population to {new_intel.total_affected_population:,}, triggered a "
                    f"secondary bridge closure, and re-optimized {len(new_routes.routes)} OR-Tools delivery leg(s). "
                    f"Updated plan staged in Human Approval Centre."
                ),
                changes=changes,
                updated_operation_id=updated_plan.operation_id,
                is_simulated=True,
            )
            self.store.what_if_result = result
            self.store.demo_status.what_if_active = True
            self.store.demo_status.rainfall_multiplier = multiplier
            self.store.demo_status.operation_id = updated_plan.operation_id

            await self.ws.broadcast("what_if_update", result.model_dump())
            await self.ws.broadcast("demo_status", self.store.demo_status.model_dump())
            await self.ws.broadcast(
                "state_update",
                {"operation_id": updated_plan.operation_id, "event": "what_if_escalated"},
            )
            return result

    async def run_custom_simulation(
        self,
        disaster_type: str,
        location_name: str,
        coordinates: Coordinates,
        severity: SeverityLevel,
        affected_population: int,
        description: Optional[str] = None,
        simulate_road_blockage: bool = True,
        auto_dispatch: bool = True,
        fast_mode: bool = False,
    ) -> ReliefPlan:
        """
        Execute the complete 8-step PSO2 Simulation Centre workflow for a user-selected
        disaster, location, and severity:
        Disaster Detection -> Incident Assessment -> Resource Allocation ->
        Logistics Planning -> Route Optimisation -> Dispatch -> Delivery -> Resolution.
        """
        from app.models.schemas import DisasterType, EmergencyReportCreate, utc_now_iso
        from app.services.store import build_simulation_timeline

        self._cancel_auto_task()
        self.store.reset_for_simulation()
        delay = 0.03 if fast_mode else 0.55

        async def _advance_timeline(step: int, detail: str, completed_up_to: int) -> None:
            tl = build_simulation_timeline(active_step=step, completed_up_to=completed_up_to)
            for item in tl:
                if item.step == step or item.step <= completed_up_to:
                    item.detail = detail if item.step == step else item.detail
                    item.timestamp = utc_now_iso()
            self.store.simulation_timeline = tl
            await self.ws.broadcast(
                "simulation_timeline",
                {"timeline": [t.model_dump() for t in tl], "active_step": step, "detail": detail},
            )
            await self.ws.broadcast("state_update", {"event": f"custom_sim_step_{step}"})

        d_type = DisasterType(disaster_type)
        op_id = self.store.new_id("OP")
        default_desc = (
            f"Simulated {severity.value} {d_type.value.replace('_', ' ')} impact in {location_name} "
            f"affecting {affected_population:,} residents with urgent relief and medical needs."
        )
        cleaned_desc = (description or "").strip()
        desc = cleaned_desc if len(cleaned_desc) >= 10 else default_desc
        req = EmergencyReportCreate(
            disaster_type=d_type,
            location_name=location_name,
            coordinates=coordinates,
            affected_population=affected_population,
            description=desc,
            severity=severity,
            vulnerable_groups=["elderly", "children"],
            reported_by="Simulation Centre Operator",
            is_simulated=True,
        )
        report = EmergencyReport(id=self.store.new_id("REP"), severity=severity, **req.model_dump(exclude={"severity"}))
        self.store.reports[report.id] = report

        # 1. Disaster Detection
        await _advance_timeline(1, f"Detecting {d_type.value} signal at {location_name}", 0)
        detected = await self.orchestrator.detection_agent.detect([report], operation_id=op_id)
        await asyncio.sleep(delay)

        # 2. Incident Assessment (Weather + Disaster Intelligence)
        await _advance_timeline(2, f"Assessing {severity.value.upper()} severity & weather risk", 1)
        weather = await self.orchestrator.weather_agent.analyze_weather(detected, operation_id=op_id)
        intel = await self.orchestrator.intelligence_agent.analyze(detected, operation_id=op_id)
        await asyncio.sleep(delay)

        # 3. Resource Allocation
        await _advance_timeline(3, "Matching food, water, medical & rescue stock across regional hubs", 2)
        resource_plan = await self.orchestrator.resource_agent.plan_allocations(intel, operation_id=op_id)
        await asyncio.sleep(delay)

        # 4. Logistics Planning
        await _advance_timeline(4, "Assigning capacity-constrained rescue vehicles", 3)
        fleet_plan = await self.orchestrator.fleet_agent.assign_fleet(intel, resource_plan, operation_id=op_id)
        await asyncio.sleep(delay)

        # 5. Route Optimisation (with optional simulated blockage)
        await _advance_timeline(5, "Solving OR-Tools delivery routes", 4)
        if simulate_road_blockage:
            mid_lat = round((coordinates.lat + 13.0067) / 2.0, 5)
            mid_lng = round((coordinates.lng + 80.2206) / 2.0, 5)
            blk = RoadBlockage(
                id=self.store.new_id("BLK"),
                name=f"Primary Corridor to {location_name.split(' ')[0]} (Blocked)",
                from_node="wh-central",
                to_node=report.id,
                coordinates=Coordinates(lat=mid_lat, lng=mid_lng),
                reason=f"Simulated {d_type.value} debris / waterlogging closure",
                active=True,
                is_simulated=True,
            )
            self.store.road_blockages[blk.id] = blk
            await self.orchestrator.monitoring_agent.report_blockage_disruption(blk, operation_id=op_id)
        route_plan = await self.orchestrator.route_agent.optimize(
            intel,
            resource_plan,
            fleet_plan,
            operation_id=op_id,
            recalculated=simulate_road_blockage,
        )
        await asyncio.sleep(delay)

        # Build Relief Plan
        plan = await self.orchestrator.relief_agent.build_relief_plan(
            operation_id=op_id,
            title=f"SIMULATED: {d_type.value.replace('_', ' ').title()} Response — {location_name}",
            report_ids=[report.id],
            intelligence=intel,
            resource_plan=resource_plan,
            fleet_plan=fleet_plan,
            route_plan=route_plan,
        )
        self.store.operations[op_id] = plan
        self.orchestrator.refresh_decision_explanations(plan, weather)

        if not auto_dispatch:
            await _advance_timeline(6, "Plan staged for operator dispatch approval", 5)
            return plan

        # 6. Dispatch
        await _advance_timeline(6, "Dispatching assigned relief vehicles", 5)
        await self.orchestrator.approve_and_dispatch(
            op_id, operator_name="Simulation Auto-Supervisor", notes="Guided simulation dispatch"
        )
        await asyncio.sleep(delay)

        # 7. Delivery
        await _advance_timeline(7, "Tracking live convoy delivery progress", 6)
        for _ in range(3):
            done = await self.orchestrator.monitoring_agent.advance_delivery_tick(plan, increment_pct=35.0)
            await self.ws.broadcast("state_update", {"operation_id": op_id, "event": "delivery_progress"})
            if done:
                break
            await asyncio.sleep(delay)

        # 8. Resolution
        self.orchestrator.record_completed_analytics(plan)
        self.orchestrator.refresh_decision_explanations(plan, weather)
        await _advance_timeline(8, f"Operation {op_id} resolved & recorded in analytics", 8)
        return plan
