"""Central in-memory operational store with Firestore sync and seeded regional data."""

from __future__ import annotations

import asyncio
import uuid
from copy import deepcopy
from typing import Dict, List, Optional

from app.config import get_settings
from app.models.schemas import (
    AgentActivityEvent,
    AgentName,
    AgentStatus,
    AgentSummary,
    Coordinates,
    DashboardSummary,
    DecisionExplanationItem,
    DemoPresentationStatus,
    DemoStageInfo,
    DisasterType,
    EmergencyReport,
    EmergencyShelter,
    Hospital,
    ImpactSummary,
    IncidentAnalyticsRecord,
    MonitoringAlert,
    OperationStatus,
    ReliefPlan,
    ResourceType,
    RoadBlockage,
    SeverityLevel,
    SimulationStatus,
    SimulationTimelineStep,
    Vehicle,
    VehicleStatus,
    VehicleType,
    Warehouse,
    WeatherIntelligenceOutput,
    WhatIfResult,
)


def _initial_warehouses() -> Dict[str, Warehouse]:
    return {
        "wh-central": Warehouse(
            id="wh-central",
            name="Central Relief Depot (Guindy)",
            coordinates=Coordinates(lat=13.0067, lng=80.2206),
            inventory={
                ResourceType.WATER_LITERS: 18000,
                ResourceType.FOOD_KITS: 4200,
                ResourceType.MEDICAL_KITS: 1450,
                ResourceType.BLANKETS: 3200,
                ResourceType.RESCUE_EQUIPMENT: 260,
            },
            is_simulated=True,
        ),
        "wh-north": Warehouse(
            id="wh-north",
            name="North Logistics Hub (Ennore)",
            coordinates=Coordinates(lat=13.1520, lng=80.2950),
            inventory={
                ResourceType.WATER_LITERS: 12000,
                ResourceType.FOOD_KITS: 2800,
                ResourceType.MEDICAL_KITS: 850,
                ResourceType.BLANKETS: 2100,
                ResourceType.RESCUE_EQUIPMENT: 190,
            },
            is_simulated=True,
        ),
        "wh-south": Warehouse(
            id="wh-south",
            name="South Medical & Staging Hub (Tambaram)",
            coordinates=Coordinates(lat=12.9249, lng=80.1000),
            inventory={
                ResourceType.WATER_LITERS: 9500,
                ResourceType.FOOD_KITS: 2200,
                ResourceType.MEDICAL_KITS: 1800,
                ResourceType.BLANKETS: 1900,
                ResourceType.RESCUE_EQUIPMENT: 160,
            },
            is_simulated=True,
        ),
    }


def _initial_hospitals() -> Dict[str, Hospital]:
    return {
        "hosp-central": Hospital(
            id="hosp-central",
            name="Metro General Trauma Hospital",
            coordinates=Coordinates(lat=13.0285, lng=80.2412),
            bed_capacity=480,
            available_beds=94,
            trauma_ready=True,
        ),
        "hosp-south": Hospital(
            id="hosp-south",
            name="Velachery Emergency Medical Centre",
            coordinates=Coordinates(lat=12.9762, lng=80.2238),
            bed_capacity=220,
            available_beds=42,
            trauma_ready=True,
        ),
        "hosp-north": Hospital(
            id="hosp-north",
            name="North Basin Civic Hospital",
            coordinates=Coordinates(lat=13.1120, lng=80.2640),
            bed_capacity=310,
            available_beds=68,
            trauma_ready=True,
        ),
    }


def _initial_shelters() -> Dict[str, EmergencyShelter]:
    return {
        "shlt-01": EmergencyShelter(
            id="shlt-01",
            name="Guindy Civic Relief Shelter",
            coordinates=Coordinates(lat=13.0124, lng=80.2120),
            capacity=1800,
            current_occupancy=420,
        ),
        "shlt-02": EmergencyShelter(
            id="shlt-02",
            name="Tambaram Higher Secondary Shelter",
            coordinates=Coordinates(lat=12.9310, lng=80.1160),
            capacity=1400,
            current_occupancy=310,
        ),
        "shlt-03": EmergencyShelter(
            id="shlt-03",
            name="Ennore Community Evacuation Hall",
            coordinates=Coordinates(lat=13.1415, lng=80.2810),
            capacity=1100,
            current_occupancy=185,
        ),
    }


def build_simulation_timeline(active_step: int = 0, completed_up_to: int = 0) -> List[SimulationTimelineStep]:
    defs = [
        (1, "DISASTER_DETECTION", "Disaster Detection"),
        (2, "INCIDENT_ASSESSMENT", "Incident Assessment"),
        (3, "RESOURCE_ALLOCATION", "Resource Allocation"),
        (4, "LOGISTICS_PLANNING", "Logistics Planning"),
        (5, "ROUTE_OPTIMISATION", "Route Optimisation"),
        (6, "DISPATCH", "Dispatch"),
        (7, "DELIVERY", "Delivery"),
        (8, "RESOLUTION", "Resolution"),
    ]
    steps: List[SimulationTimelineStep] = []
    for num, code, label in defs:
        status = "completed" if num <= completed_up_to else "active" if num == active_step else "pending"
        steps.append(SimulationTimelineStep(step=num, code=code, label=label, status=status))
    return steps


def _initial_vehicles() -> Dict[str, Vehicle]:
    return {
        "veh-01": Vehicle(
            id="veh-01",
            callsign="RESQ-AMP-01",
            vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
            capacity_units=3600,
            current_coordinates=Coordinates(lat=13.0067, lng=80.2206),
            home_warehouse_id="wh-central",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=42.0,
            flood_capable=True,
        ),
        "veh-02": Vehicle(
            id="veh-02",
            callsign="RESQ-HVY-02",
            vehicle_type=VehicleType.HEAVY_RELIEF_TRUCK,
            capacity_units=4500,
            current_coordinates=Coordinates(lat=13.0067, lng=80.2206),
            home_warehouse_id="wh-central",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=48.0,
            flood_capable=True,
        ),
        "veh-03": Vehicle(
            id="veh-03",
            callsign="RESQ-MED-03",
            vehicle_type=VehicleType.MEDICAL_VAN,
            capacity_units=2200,
            current_coordinates=Coordinates(lat=12.9249, lng=80.1000),
            home_warehouse_id="wh-south",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=55.0,
            flood_capable=True,
        ),
        "veh-04": Vehicle(
            id="veh-04",
            callsign="RESQ-BOAT-04",
            vehicle_type=VehicleType.RESCUE_BOAT_CARRIER,
            capacity_units=2800,
            current_coordinates=Coordinates(lat=13.1520, lng=80.2950),
            home_warehouse_id="wh-north",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=40.0,
            flood_capable=True,
        ),
        "veh-05": Vehicle(
            id="veh-05",
            callsign="RESQ-4X4-05",
            vehicle_type=VehicleType.UTILITY_4X4,
            capacity_units=1900,
            current_coordinates=Coordinates(lat=13.1520, lng=80.2950),
            home_warehouse_id="wh-north",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=52.0,
            flood_capable=True,
        ),
        "veh-06": Vehicle(
            id="veh-06",
            callsign="RESQ-AMP-06",
            vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
            capacity_units=3400,
            current_coordinates=Coordinates(lat=12.9249, lng=80.1000),
            home_warehouse_id="wh-south",
            status=VehicleStatus.AVAILABLE,
            speed_kmh=44.0,
            flood_capable=True,
        ),
    }


def _initial_analytics() -> List[IncidentAnalyticsRecord]:
    return [
        IncidentAnalyticsRecord(
            operation_id="OP-SIM-2026-081",
            title="Coastal Cyclone Surge - Ennore Basin",
            disaster_type=DisasterType.CYCLONE,
            locations_count=2,
            total_affected_population=6400,
            response_time_minutes=18.4,
            resources_distributed={
                ResourceType.WATER_LITERS: 6200,
                ResourceType.FOOD_KITS: 1450,
                ResourceType.MEDICAL_KITS: 320,
                ResourceType.BLANKETS: 900,
                ResourceType.RESCUE_EQUIPMENT: 45,
            },
            total_units_distributed=8915,
            status=OperationStatus.COMPLETED,
            completed_at="2026-12-02T14:22:00Z",
            is_simulated=True,
        ),
        IncidentAnalyticsRecord(
            operation_id="OP-SIM-2026-094",
            title="Substation Waterlogging & Evacuation - Velachery",
            disaster_type=DisasterType.FLOOD,
            locations_count=3,
            total_affected_population=9850,
            response_time_minutes=14.2,
            resources_distributed={
                ResourceType.WATER_LITERS: 8400,
                ResourceType.FOOD_KITS: 2100,
                ResourceType.MEDICAL_KITS: 480,
                ResourceType.BLANKETS: 1350,
                ResourceType.RESCUE_EQUIPMENT: 72,
            },
            total_units_distributed=12402,
            status=OperationStatus.COMPLETED,
            completed_at="2026-12-05T09:45:00Z",
            is_simulated=True,
        ),
        IncidentAnalyticsRecord(
            operation_id="OP-SIM-2026-102",
            title="Flash Runoff & Bridge Closure - Mudichur",
            disaster_type=DisasterType.LANDSLIDE,
            locations_count=1,
            total_affected_population=2300,
            response_time_minutes=11.8,
            resources_distributed={
                ResourceType.WATER_LITERS: 2400,
                ResourceType.FOOD_KITS: 650,
                ResourceType.MEDICAL_KITS: 190,
                ResourceType.BLANKETS: 500,
                ResourceType.RESCUE_EQUIPMENT: 38,
            },
            total_units_distributed=3778,
            status=OperationStatus.COMPLETED,
            completed_at="2026-12-06T19:10:00Z",
            is_simulated=True,
        ),
    ]


def build_demo_stages(completed_up_to: int = 0) -> List[DemoStageInfo]:
    defs = [
        (1, "DISASTER_DETECTED", "Disaster Detected", "3 flood emergency zones detected & mapped"),
        (2, "WEATHER_INTELLIGENCE", "Weather Intelligence", "Rainfall, 6h forecast & rising flood risk"),
        (3, "AI_AGENT_ACTIVATION", "AI Agent Activation", "7 specialized agents collaborate via JSON"),
        (4, "RESOURCE_ALLOCATION", "Resource Allocation", "Stock matching, shortages & zero over-allocation"),
        (5, "ROUTE_OPTIMISATION", "Route Optimisation", "OR-Tools routing & live road closure detour"),
        (6, "RESPONSE_PLAN", "Response Plan", "Unified relief schedule & AI decision rationale"),
        (7, "HUMAN_APPROVAL", "Human Approval & Dispatch", "Supervisor gate, live dispatch & impact metrics"),
    ]
    return [
        DemoStageInfo(
            stage=s,
            code=code,
            title=title,
            subtitle=sub,
            completed=(s <= completed_up_to),
        )
        for s, code, title, sub in defs
    ]


class OperationalStore:
    """Holds all live & simulated ResQSwarm state in memory."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.reports: Dict[str, EmergencyReport] = {}
        self.warehouses: Dict[str, Warehouse] = _initial_warehouses()
        self.hospitals: Dict[str, Hospital] = _initial_hospitals()
        self.shelters: Dict[str, EmergencyShelter] = _initial_shelters()
        self.vehicles: Dict[str, Vehicle] = _initial_vehicles()
        self.road_blockages: Dict[str, RoadBlockage] = {}
        self.operations: Dict[str, ReliefPlan] = {}
        self.agent_activities: List[AgentActivityEvent] = []
        self.alerts: List[MonitoringAlert] = []
        self.analytics: List[IncidentAnalyticsRecord] = _initial_analytics()
        self.weather_output: Optional[WeatherIntelligenceOutput] = None
        self.decision_explanations: List[DecisionExplanationItem] = []
        self.what_if_result: Optional[WhatIfResult] = None
        self.simulation_timeline: List[SimulationTimelineStep] = build_simulation_timeline(0, 0)
        self.demo_status: DemoPresentationStatus = DemoPresentationStatus(
            stages=build_demo_stages(0)
        )
        self.simulation_status: SimulationStatus = SimulationStatus(
            running=False,
            phase="idle",
            step_index=0,
            total_steps=14,
            operation_id=None,
            blocked_road_simulated=False,
            message="System ready. Submit reports or launch a simulation.",
        )

    @property
    def lock(self) -> asyncio.Lock:
        """Async lock guarding multi-step operational state transitions."""
        return self._lock

    def reset_for_simulation(self) -> None:
        """Reset operational state cleanly while preserving seeded historical analytics."""
        self.reports.clear()
        self.warehouses = _initial_warehouses()
        self.hospitals = _initial_hospitals()
        self.shelters = _initial_shelters()
        self.vehicles = _initial_vehicles()
        self.road_blockages.clear()
        self.operations.clear()
        self.agent_activities.clear()
        self.alerts.clear()
        self.analytics = _initial_analytics()
        self.weather_output = None
        self.decision_explanations.clear()
        self.what_if_result = None
        self.simulation_timeline = build_simulation_timeline(0, 0)
        self.demo_status = DemoPresentationStatus(stages=build_demo_stages(0))
        self.simulation_status = SimulationStatus(
            running=False,
            phase="idle",
            step_index=0,
            total_steps=14,
            operation_id=None,
            blocked_road_simulated=False,
            message="Operational state reset.",
        )

    def new_id(self, prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"

    def get_dashboard_summary(self) -> DashboardSummary:
        settings = get_settings()
        active_reports = [r for r in self.reports.values() if r.status != "resolved"]
        severities = [r.severity for r in active_reports if r.severity is not None]
        severity_order = {
            SeverityLevel.CRITICAL: 4,
            SeverityLevel.HIGH: 3,
            SeverityLevel.MODERATE: 2,
            SeverityLevel.LOW: 1,
        }
        highest_severity: Optional[SeverityLevel] = None
        if severities:
            highest_severity = max(severities, key=lambda s: severity_order.get(s, 0))

        available_vehicles = sum(1 for v in self.vehicles.values() if v.status == VehicleStatus.AVAILABLE)
        total_resources = sum(
            sum(wh.inventory.values()) for wh in self.warehouses.values()
        )

        pending_deliveries = 0
        in_transit_deliveries = 0
        awaiting_approval_count = 0
        for op in self.operations.values():
            if op.status == OperationStatus.AWAITING_APPROVAL:
                awaiting_approval_count += 1
            for item in op.delivery_schedule:
                if item.status in ("pending_approval", "scheduled"):
                    pending_deliveries += 1
                elif item.status in ("en_route", "delivering", "rerouted"):
                    in_transit_deliveries += 1

        completed_ops = sum(1 for a in self.analytics if a.status == OperationStatus.COMPLETED)
        active_blockages = sum(1 for b in self.road_blockages.values() if b.active)

        return DashboardSummary(
            active_emergencies=len(active_reports),
            affected_locations=len({r.location_name for r in active_reports}),
            highest_severity=highest_severity,
            available_vehicles=available_vehicles,
            total_vehicles=len(self.vehicles),
            total_resources_available=total_resources,
            pending_deliveries=pending_deliveries,
            in_transit_deliveries=in_transit_deliveries,
            completed_operations=completed_ops,
            awaiting_approval_count=awaiting_approval_count,
            active_road_blockages=active_blockages,
            demo_mode=settings.demo_mode or not settings.has_gemini_key,
        )

    def snapshot_inventory(self) -> Dict[str, Dict[ResourceType, int]]:
        return {
            wh_id: deepcopy(wh.inventory) for wh_id, wh in self.warehouses.items()
        }

    def compute_impact_summary(self) -> ImpactSummary:
        """Calculate deterministic impact metrics from active/latest operation."""
        ops = list(self.operations.values())
        latest: Optional[ReliefPlan] = ops[-1] if ops else None
        if not latest:
            return ImpactSummary(
                operation_id=None,
                total_affected_locations=len(self.reports),
                total_affected_population=sum(r.affected_population for r in self.reports.values()),
                resources_allocated=0,
                resources_requested=0,
                delivery_coverage_pct=0.0,
                vehicles_deployed=0,
                deliveries_completed=0,
                total_deliveries=0,
                optimized_distance_km=0.0,
                avg_eta_minutes=0.0,
                detours_avoided=0,
                is_simulated=True,
            )

        requested_total = sum(
            sum(a.required_resources.values()) for a in latest.intelligence.assessments
        ) or 1
        allocated_total = latest.resource_plan.total_units_allocated
        coverage_pct = min(100.0, round((allocated_total / requested_total) * 100.0, 1))
        unique_vehicles = {d.vehicle_id for d in latest.delivery_schedule}
        completed_deliveries = sum(
            1 for d in latest.delivery_schedule if d.status == "delivered" or d.progress_pct >= 100.0
        )
        avg_eta = (
            round(
                sum(d.eta_minutes for d in latest.delivery_schedule) / max(1, len(latest.delivery_schedule)),
                1,
            )
            if latest.delivery_schedule
            else 0.0
        )
        detours_avoided = sum(1 for r in latest.route_plan.routes if r.avoids_blockages)

        return ImpactSummary(
            operation_id=latest.operation_id,
            total_affected_locations=len(latest.intelligence.assessments),
            total_affected_population=latest.intelligence.total_affected_population,
            resources_allocated=allocated_total,
            resources_requested=requested_total,
            delivery_coverage_pct=coverage_pct,
            vehicles_deployed=len(unique_vehicles),
            deliveries_completed=completed_deliveries,
            total_deliveries=len(latest.delivery_schedule),
            optimized_distance_km=latest.route_plan.total_distance_km,
            avg_eta_minutes=avg_eta,
            detours_avoided=detours_avoided,
            is_simulated=latest.is_simulated,
        )

    def get_agent_summaries(self) -> List[AgentSummary]:
        """Compute live summary metrics for the six core PSO2 Autonomous Swarm Agents."""
        latest_events: Dict[AgentName, AgentActivityEvent] = {}
        completed_counts: Dict[AgentName, int] = {}
        for ev in self.agent_activities:
            latest_events[ev.agent_name] = ev
            if ev.status == AgentStatus.COMPLETED:
                completed_counts[ev.agent_name] = completed_counts.get(ev.agent_name, 0) + 1

        total_allocated = sum(
            op.resource_plan.total_units_allocated for op in self.operations.values()
        )
        total_routes = sum(len(op.route_plan.routes) for op in self.operations.values())
        total_deliveries = sum(len(op.delivery_schedule) for op in self.operations.values())

        specs = [
            (
                AgentName.DISASTER_DETECTION,
                "Disaster Detection Agent",
                "Ingests hazard signals, deduplicates reports & verifies affected coordinates",
                len(self.reports),
            ),
            (
                AgentName.DISASTER_INTELLIGENCE,
                "Incident Assessment Agent",
                "Scores severity, urgency (1-100), vulnerable groups & supply requirements",
                sum(r.affected_population for r in self.reports.values()),
            ),
            (
                AgentName.RESOURCE_MANAGEMENT,
                "Resource Allocation Agent",
                "Matches Food, Water, Medical & Rescue stock without over-allocation",
                total_allocated,
            ),
            (
                AgentName.FLEET_MANAGEMENT,
                "Logistics Planning Agent",
                "Assigns capacity-constrained vehicles & manages depot dispatch readiness",
                sum(len(op.fleet_plan.assignments) for op in self.operations.values()),
            ),
            (
                AgentName.ROUTE_OPTIMIZATION,
                "Route Optimisation Agent",
                "Computes shortest feasible routes & block-avoiding detours via OR-Tools",
                total_routes,
            ),
            (
                AgentName.RELIEF_COORDINATION,
                "Coordination Agent",
                "Synthesizes relief schedules, enforces human approval & tracks resolution",
                total_deliveries,
            ),
        ]

        summaries: List[AgentSummary] = []
        for key, name, role, handled in specs:
            ev = latest_events.get(key)
            # Fall back to orchestrator/monitoring completed counts when relevant
            ops_done = completed_counts.get(key, 0)
            if key == AgentName.RELIEF_COORDINATION:
                ops_done += sum(
                    1 for op in self.operations.values() if op.status == OperationStatus.COMPLETED
                )
            summaries.append(
                AgentSummary(
                    agent_key=key,
                    name=name,
                    role=role,
                    status=ev.status if ev else AgentStatus.IDLE,
                    assigned_task=ev.task if ev else "Standing by for incoming incident trigger",
                    latest_decision=(
                        ev.decisions_made[-1]
                        if ev and ev.decisions_made
                        else "Awaiting operational payload"
                    ),
                    resources_handled=handled,
                    completed_operations=ops_done,
                    last_updated=ev.timestamp if ev else None,
                )
            )
        return summaries


store = OperationalStore()
