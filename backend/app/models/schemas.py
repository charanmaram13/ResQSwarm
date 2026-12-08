"""Validated Pydantic schemas for ResQSwarm API, agents, and optimization."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DisasterType(str, Enum):
    FLOOD = "flood"
    EARTHQUAKE = "earthquake"
    CYCLONE = "cyclone"
    WILDFIRE = "wildfire"
    LANDSLIDE = "landslide"
    INFRASTRUCTURE_COLLAPSE = "infrastructure_collapse"


class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MODERATE = "moderate"
    LOW = "low"


class ResourceType(str, Enum):
    WATER_LITERS = "water_liters"
    FOOD_KITS = "food_kits"
    MEDICAL_KITS = "medical_kits"
    BLANKETS = "blankets"
    RESCUE_EQUIPMENT = "rescue_equipment"


class VehicleType(str, Enum):
    AMPHIBIOUS_TRUCK = "amphibious_truck"
    HEAVY_RELIEF_TRUCK = "heavy_relief_truck"
    MEDICAL_VAN = "medical_van"
    RESCUE_BOAT_CARRIER = "rescue_boat_carrier"
    UTILITY_4X4 = "utility_4x4"


class VehicleStatus(str, Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    EN_ROUTE = "en_route"
    DELIVERING = "delivering"
    RETURNING = "returning"
    DELAYED = "delayed"
    MAINTENANCE = "maintenance"


class OperationStatus(str, Enum):
    ANALYZING = "analyzing"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    DISPATCHED = "dispatched"
    IN_PROGRESS = "in_progress"
    REROUTING = "rerouting"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentName(str, Enum):
    COMMAND_ORCHESTRATOR = "command_orchestrator"
    DISASTER_DETECTION = "disaster_detection"
    WEATHER_INTELLIGENCE = "weather_intelligence"
    DISASTER_INTELLIGENCE = "disaster_intelligence"
    RESOURCE_MANAGEMENT = "resource_management"
    FLEET_MANAGEMENT = "fleet_management"
    ROUTE_OPTIMIZATION = "route_optimization"
    RELIEF_COORDINATION = "relief_coordination"
    MONITORING = "monitoring"


class AgentStatus(str, Enum):
    IDLE = "idle"
    WORKING = "working"
    COMPLETED = "completed"
    WARNING = "warning"
    ERROR = "error"


class Coordinates(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class EmergencyReportCreate(BaseModel):
    disaster_type: DisasterType
    location_name: str = Field(..., min_length=2, max_length=120)
    coordinates: Coordinates
    affected_population: int = Field(..., ge=1, le=5_000_000)
    description: str = Field(..., min_length=10, max_length=2000)
    severity: Optional[SeverityLevel] = None
    vulnerable_groups: List[str] = Field(default_factory=list, max_length=10)
    reported_by: str = Field(default="Field Dispatcher", min_length=2, max_length=80)
    is_simulated: bool = Field(default=True)

    @field_validator("location_name", "description", "reported_by")
    @classmethod
    def sanitize_text(cls, value: str) -> str:
        cleaned = re.sub(r"[<>]", "", value).strip()
        if not cleaned:
            raise ValueError("Text field cannot be empty after sanitization")
        return cleaned

    @field_validator("vulnerable_groups")
    @classmethod
    def sanitize_groups(cls, groups: List[str]) -> List[str]:
        return [re.sub(r"[<>]", "", g).strip()[:60] for g in groups if g.strip()]


class EmergencyReport(EmergencyReportCreate):
    id: str
    created_at: str = Field(default_factory=utc_now_iso)
    severity: Optional[SeverityLevel] = None
    urgency_score: Optional[int] = Field(default=None, ge=0, le=100)
    status: str = "reported"


class DisasterIntelligenceItem(BaseModel):
    report_id: str
    location_name: str
    coordinates: Coordinates
    disaster_type: DisasterType
    severity: SeverityLevel
    urgency_score: int = Field(..., ge=1, le=100)
    affected_population: int = Field(..., ge=1)
    estimated_vulnerable_population: int = Field(..., ge=0)
    vulnerable_groups: List[str] = Field(default_factory=list)
    priority_rank: int = Field(..., ge=1)
    required_resources: Dict[ResourceType, int]
    key_risks: List[str]
    reasoning: str
    ai_provider: str = "simulated-deterministic"

    @field_validator("required_resources")
    @classmethod
    def validate_non_negative_resources(cls, v: Dict[ResourceType, int]) -> Dict[ResourceType, int]:
        for rt, qty in v.items():
            if qty < 0:
                raise ValueError(f"Resource quantity for {rt.value} must be non-negative")
        return v


class DisasterIntelligenceOutput(BaseModel):
    assessments: List[DisasterIntelligenceItem]
    total_affected_population: int
    highest_severity: SeverityLevel
    summary: str
    ai_provider: str


class Warehouse(BaseModel):
    id: str
    name: str
    coordinates: Coordinates
    inventory: Dict[ResourceType, int]
    is_simulated: bool = True


class Hospital(BaseModel):
    id: str
    name: str
    coordinates: Coordinates
    bed_capacity: int = Field(..., ge=10)
    available_beds: int = Field(..., ge=0)
    trauma_ready: bool = True
    is_simulated: bool = True


class EmergencyShelter(BaseModel):
    id: str
    name: str
    coordinates: Coordinates
    capacity: int = Field(..., ge=10)
    current_occupancy: int = Field(..., ge=0)
    is_simulated: bool = True


class ResourceAllocation(BaseModel):
    location_id: str
    location_name: str
    warehouse_id: str
    warehouse_name: str
    allocated: Dict[ResourceType, int]
    requested: Dict[ResourceType, int]
    fulfillment_pct: float = Field(..., ge=0.0, le=100.0)
    priority_rank: int


class ResourceShortage(BaseModel):
    location_id: str
    location_name: str
    resource: ResourceType
    shortfall_units: int = Field(..., ge=1)
    severity: SeverityLevel


class ResourcePlanOutput(BaseModel):
    allocations: List[ResourceAllocation]
    shortages: List[ResourceShortage]
    remaining_inventory: Dict[str, Dict[ResourceType, int]]
    total_units_allocated: int
    warnings: List[str] = Field(default_factory=list)
    reasoning: str


class Vehicle(BaseModel):
    id: str
    callsign: str
    vehicle_type: VehicleType
    capacity_units: int = Field(..., ge=100)
    current_coordinates: Coordinates
    home_warehouse_id: str
    status: VehicleStatus = VehicleStatus.AVAILABLE
    assigned_operation_id: Optional[str] = None
    assigned_location_name: Optional[str] = None
    speed_kmh: float = Field(default=45.0, ge=5.0, le=140.0)
    flood_capable: bool = True
    is_simulated: bool = True


class VehicleAssignment(BaseModel):
    vehicle_id: str
    callsign: str
    vehicle_type: VehicleType
    warehouse_id: str
    target_location_id: str
    target_location_name: str
    assigned_load_units: int
    capacity_units: int
    utilization_pct: float


class FleetPlanOutput(BaseModel):
    assignments: List[VehicleAssignment]
    unassigned_locations: List[str] = Field(default_factory=list)
    available_vehicle_count: int
    reasoning: str


class RoadBlockage(BaseModel):
    id: str
    name: str
    from_node: str
    to_node: str
    coordinates: Coordinates
    reason: str
    active: bool = True
    created_at: str = Field(default_factory=utc_now_iso)
    is_simulated: bool = True


class RouteWaypoint(BaseModel):
    node_id: str
    label: str
    coordinates: Coordinates


class OptimizedRoute(BaseModel):
    route_id: str
    vehicle_id: str
    vehicle_callsign: str
    origin_warehouse_id: str
    origin_name: str
    destination_location_id: str
    destination_name: str
    waypoints: List[RouteWaypoint]
    total_distance_km: float = Field(..., ge=0.0)
    estimated_duration_min: float = Field(..., ge=0.0)
    load_units: int
    priority_rank: int
    avoids_blockages: List[str] = Field(default_factory=list)
    status: str = "planned"
    progress_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    solver_method: str = "google-ortools-vrp"


class RouteOptimizationOutput(BaseModel):
    routes: List[OptimizedRoute]
    total_distance_km: float
    total_estimated_duration_min: float
    active_blockages_considered: List[str]
    recalculated: bool = False
    solver_status: str
    reasoning: str


class DeliveryScheduleItem(BaseModel):
    delivery_id: str
    location_id: str
    location_name: str
    vehicle_id: str
    vehicle_callsign: str
    warehouse_name: str
    resources: Dict[ResourceType, int]
    eta_minutes: float
    distance_km: float
    priority_rank: int
    status: str = "pending_approval"
    progress_pct: float = 0.0


class ReliefPlan(BaseModel):
    operation_id: str
    title: str
    status: OperationStatus = OperationStatus.AWAITING_APPROVAL
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    report_ids: List[str]
    intelligence: DisasterIntelligenceOutput
    resource_plan: ResourcePlanOutput
    fleet_plan: FleetPlanOutput
    route_plan: RouteOptimizationOutput
    delivery_schedule: List[DeliveryScheduleItem]
    explanation: str
    requires_human_approval: bool = True
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    rejection_reason: Optional[str] = None
    is_simulated: bool = True


class ApprovalDecisionRequest(BaseModel):
    operator_name: str = Field(default="Command Supervisor", min_length=2, max_length=80)
    notes: str = Field(default="", max_length=500)

    @field_validator("operator_name", "notes")
    @classmethod
    def sanitize(cls, v: str) -> str:
        return re.sub(r"[<>]", "", v).strip()


class RoadBlockageCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    from_node: str = Field(..., min_length=2, max_length=80)
    to_node: str = Field(..., min_length=2, max_length=80)
    coordinates: Coordinates
    reason: str = Field(..., min_length=3, max_length=300)

    @field_validator("name", "from_node", "to_node", "reason")
    @classmethod
    def sanitize_fields(cls, v: str) -> str:
        return re.sub(r"[<>]", "", v).strip()


class AgentActivityEvent(BaseModel):
    id: str
    operation_id: Optional[str] = None
    agent_name: AgentName
    display_name: str
    task: str
    status: AgentStatus
    input_summary: Dict[str, Any] = Field(default_factory=dict)
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    decisions_made: List[str] = Field(default_factory=list)
    reasoning: str = ""
    timestamp: str = Field(default_factory=utc_now_iso)


class MonitoringAlert(BaseModel):
    id: str
    operation_id: str
    delivery_id: Optional[str] = None
    severity: SeverityLevel
    title: str
    message: str
    triggered_reassessment: bool = False
    resolved: bool = False
    created_at: str = Field(default_factory=utc_now_iso)


class IncidentAnalyticsRecord(BaseModel):
    operation_id: str
    title: str
    disaster_type: DisasterType
    locations_count: int
    total_affected_population: int
    response_time_minutes: float
    resources_distributed: Dict[ResourceType, int]
    total_units_distributed: int
    status: OperationStatus
    completed_at: str
    is_simulated: bool = True


class DashboardSummary(BaseModel):
    active_emergencies: int
    affected_locations: int
    highest_severity: Optional[SeverityLevel] = None
    available_vehicles: int
    total_vehicles: int
    total_resources_available: int
    pending_deliveries: int
    in_transit_deliveries: int
    completed_operations: int
    awaiting_approval_count: int
    active_road_blockages: int
    demo_mode: bool


class SimulationStatus(BaseModel):
    running: bool
    phase: str
    step_index: int
    total_steps: int
    operation_id: Optional[str] = None
    blocked_road_simulated: bool = False
    message: str
    is_simulated: bool = True


class WeatherRiskLevel(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    EXTREME = "extreme"


class WeatherDataSource(str, Enum):
    LIVE = "live"
    CACHED = "cached"
    SIMULATED = "simulated"


class WeatherAssessment(BaseModel):
    location_id: str
    location_name: str
    coordinates: Coordinates
    temperature_c: float
    rainfall_mm_hr: float = Field(..., ge=0.0)
    forecast_6h_rainfall_mm: float = Field(..., ge=0.0)
    precipitation_prob_pct: int = Field(..., ge=0, le=100)
    wind_kmh: float = Field(..., ge=0.0)
    risk_level: WeatherRiskLevel
    risk_trend: str = "rising"
    risk_reason: str
    data_source: WeatherDataSource = WeatherDataSource.SIMULATED
    updated_at: str = Field(default_factory=utc_now_iso)


class WeatherIntelligenceOutput(BaseModel):
    assessments: List[WeatherAssessment]
    highest_risk: WeatherRiskLevel
    data_source: WeatherDataSource
    escalated_rainfall_multiplier: float = 1.0
    summary: str


class DecisionExplanationItem(BaseModel):
    id: str
    operation_id: Optional[str] = None
    situation_detected: str
    data_considered: List[str]
    agent_responsible: str
    decision_made: str
    reason: str
    resulting_action: str
    timestamp: str = Field(default_factory=utc_now_iso)


class DemoStageInfo(BaseModel):
    stage: int = Field(..., ge=1, le=7)
    code: str
    title: str
    subtitle: str
    completed: bool = False


class DemoPresentationStatus(BaseModel):
    active: bool = False
    paused: bool = False
    current_stage: int = Field(default=0, ge=0, le=7)
    total_stages: int = 7
    stage_code: str = "IDLE"
    stage_title: str = "Ready to Launch Hackathon Demo"
    stage_description: str = "Click START HACKATHON DEMO to begin the guided 7-stage walkthrough."
    auto_advance: bool = True
    operation_id: Optional[str] = None
    what_if_active: bool = False
    rainfall_multiplier: float = 1.0
    stages: List[DemoStageInfo] = Field(default_factory=list)


class WhatIfDeltaItem(BaseModel):
    metric: str
    before: str
    after: str
    reason: str


class WhatIfResult(BaseModel):
    triggered_at: str = Field(default_factory=utc_now_iso)
    scenario_name: str
    rainfall_multiplier: float
    summary: str
    changes: List[WhatIfDeltaItem]
    updated_operation_id: Optional[str] = None
    is_simulated: bool = True


class ImpactSummary(BaseModel):
    operation_id: Optional[str] = None
    total_affected_locations: int
    total_affected_population: int
    resources_allocated: int
    resources_requested: int
    delivery_coverage_pct: float
    vehicles_deployed: int
    deliveries_completed: int
    total_deliveries: int
    optimized_distance_km: float
    avg_eta_minutes: float
    detours_avoided: int
    is_simulated: bool = True


class AgentSummary(BaseModel):
    agent_key: AgentName
    name: str
    role: str
    status: AgentStatus
    assigned_task: str
    latest_decision: str
    resources_handled: int
    completed_operations: int
    last_updated: Optional[str] = None


class CustomSimulationRequest(BaseModel):
    disaster_type: DisasterType = DisasterType.FLOOD
    location_name: str = Field(..., min_length=2, max_length=120)
    coordinates: Coordinates
    severity: SeverityLevel = SeverityLevel.HIGH
    affected_population: int = Field(..., ge=10, le=5_000_000)
    description: Optional[str] = Field(default=None, max_length=1000)
    simulate_road_blockage: bool = True
    auto_dispatch: bool = True

    @field_validator("location_name")
    @classmethod
    def sanitize_location(cls, v: str) -> str:
        cleaned = re.sub(r"[<>]", "", v).strip()
        if len(cleaned) < 2:
            raise ValueError("location_name must contain at least 2 valid characters")
        return cleaned

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = re.sub(r"[<>]", "", v).strip()
        return cleaned or None


class SimulationTimelineStep(BaseModel):
    step: int
    code: str
    label: str
    status: str  # pending | active | completed
    detail: str = ""
    timestamp: Optional[str] = None


class SafeSettingsView(BaseModel):
    app_env: str
    demo_mode: bool
    require_auth: bool
    gemini_configured: bool
    google_maps_configured: bool
    firebase_configured: bool
    weather_configured: bool
    ortools_active: bool = True


class SettingsUpdateRequest(BaseModel):
    demo_mode: Optional[bool] = None
