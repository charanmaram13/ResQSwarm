export type DisasterType =
  | "flood"
  | "earthquake"
  | "cyclone"
  | "wildfire"
  | "landslide"
  | "infrastructure_collapse";

export type SeverityLevel = "critical" | "high" | "moderate" | "low";

export type ResourceType =
  | "water_liters"
  | "food_kits"
  | "medical_kits"
  | "blankets"
  | "rescue_equipment";

export type VehicleStatus =
  | "available"
  | "assigned"
  | "en_route"
  | "delivering"
  | "returning"
  | "delayed"
  | "maintenance";

export type OperationStatus =
  | "analyzing"
  | "awaiting_approval"
  | "approved"
  | "rejected"
  | "dispatched"
  | "in_progress"
  | "rerouting"
  | "completed"
  | "failed";

export type AgentName =
  | "command_orchestrator"
  | "disaster_detection"
  | "weather_intelligence"
  | "disaster_intelligence"
  | "resource_management"
  | "fleet_management"
  | "route_optimization"
  | "relief_coordination"
  | "monitoring";

export type AgentStatus = "idle" | "working" | "completed" | "warning" | "error";

export interface Coordinates {
  lat: number;
  lng: number;
}

export interface EmergencyReportCreate {
  disaster_type: DisasterType;
  location_name: string;
  coordinates: Coordinates;
  affected_population: number;
  description: string;
  severity?: SeverityLevel | null;
  vulnerable_groups: string[];
  reported_by: string;
  is_simulated: boolean;
}

export interface EmergencyReport extends EmergencyReportCreate {
  id: string;
  created_at: string;
  severity: SeverityLevel | null;
  urgency_score: number | null;
  status: string;
}

export interface DisasterIntelligenceItem {
  report_id: string;
  location_name: string;
  coordinates: Coordinates;
  disaster_type: DisasterType;
  severity: SeverityLevel;
  urgency_score: number;
  affected_population: number;
  estimated_vulnerable_population: number;
  vulnerable_groups: string[];
  priority_rank: number;
  required_resources: Record<ResourceType, number>;
  key_risks: string[];
  reasoning: string;
  ai_provider: string;
}

export interface DisasterIntelligenceOutput {
  assessments: DisasterIntelligenceItem[];
  total_affected_population: number;
  highest_severity: SeverityLevel;
  summary: string;
  ai_provider: string;
}

export interface Warehouse {
  id: string;
  name: string;
  coordinates: Coordinates;
  inventory: Record<ResourceType, number>;
  is_simulated: boolean;
}

export interface Hospital {
  id: string;
  name: string;
  coordinates: Coordinates;
  bed_capacity: number;
  available_beds: number;
  trauma_ready: boolean;
  is_simulated: boolean;
}

export interface EmergencyShelter {
  id: string;
  name: string;
  coordinates: Coordinates;
  capacity: number;
  current_occupancy: number;
  is_simulated: boolean;
}

export interface ResourceAllocation {
  location_id: string;
  location_name: string;
  warehouse_id: string;
  warehouse_name: string;
  allocated: Record<ResourceType, number>;
  requested: Record<ResourceType, number>;
  fulfillment_pct: number;
  priority_rank: number;
}

export interface ResourceShortage {
  location_id: string;
  location_name: string;
  resource: ResourceType;
  shortfall_units: number;
  severity: SeverityLevel;
}

export interface ResourcePlanOutput {
  allocations: ResourceAllocation[];
  shortages: ResourceShortage[];
  remaining_inventory: Record<string, Record<ResourceType, number>>;
  total_units_allocated: number;
  warnings: string[];
  reasoning: string;
}

export interface Vehicle {
  id: string;
  callsign: string;
  vehicle_type: string;
  capacity_units: number;
  current_coordinates: Coordinates;
  home_warehouse_id: string;
  status: VehicleStatus;
  assigned_operation_id: string | null;
  assigned_location_name: string | null;
  speed_kmh: number;
  flood_capable: boolean;
  is_simulated: boolean;
}

export interface VehicleAssignment {
  vehicle_id: string;
  callsign: string;
  vehicle_type: string;
  warehouse_id: string;
  target_location_id: string;
  target_location_name: string;
  assigned_load_units: number;
  capacity_units: number;
  utilization_pct: number;
}

export interface FleetPlanOutput {
  assignments: VehicleAssignment[];
  unassigned_locations: string[];
  available_vehicle_count: number;
  reasoning: string;
}

export interface RoadBlockage {
  id: string;
  name: string;
  from_node: string;
  to_node: string;
  coordinates: Coordinates;
  reason: string;
  active: boolean;
  created_at: string;
  is_simulated: boolean;
}

export interface RouteWaypoint {
  node_id: string;
  label: string;
  coordinates: Coordinates;
}

export interface OptimizedRoute {
  route_id: string;
  vehicle_id: string;
  vehicle_callsign: string;
  origin_warehouse_id: string;
  origin_name: string;
  destination_location_id: string;
  destination_name: string;
  waypoints: RouteWaypoint[];
  total_distance_km: number;
  estimated_duration_min: number;
  load_units: number;
  priority_rank: number;
  avoids_blockages: string[];
  status: string;
  progress_pct: number;
  solver_method: string;
}

export interface RouteOptimizationOutput {
  routes: OptimizedRoute[];
  total_distance_km: number;
  total_estimated_duration_min: number;
  active_blockages_considered: string[];
  recalculated: boolean;
  solver_status: string;
  reasoning: string;
}

export interface DeliveryScheduleItem {
  delivery_id: string;
  location_id: string;
  location_name: string;
  vehicle_id: string;
  vehicle_callsign: string;
  warehouse_name: string;
  resources: Record<ResourceType, number>;
  eta_minutes: number;
  distance_km: number;
  priority_rank: number;
  status: string;
  progress_pct: number;
}

export interface ReliefPlan {
  operation_id: string;
  title: string;
  status: OperationStatus;
  created_at: string;
  updated_at: string;
  report_ids: string[];
  intelligence: DisasterIntelligenceOutput;
  resource_plan: ResourcePlanOutput;
  fleet_plan: FleetPlanOutput;
  route_plan: RouteOptimizationOutput;
  delivery_schedule: DeliveryScheduleItem[];
  explanation: string;
  requires_human_approval: boolean;
  approved_by: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  is_simulated: boolean;
}

export interface AgentActivityEvent {
  id: string;
  operation_id: string | null;
  agent_name: AgentName;
  display_name: string;
  task: string;
  status: AgentStatus;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  decisions_made: string[];
  reasoning: string;
  timestamp: string;
}

export interface MonitoringAlert {
  id: string;
  operation_id: string;
  delivery_id: string | null;
  severity: SeverityLevel;
  title: string;
  message: string;
  triggered_reassessment: boolean;
  resolved: boolean;
  created_at: string;
}

export interface IncidentAnalyticsRecord {
  operation_id: string;
  title: string;
  disaster_type: DisasterType;
  locations_count: number;
  total_affected_population: number;
  response_time_minutes: number;
  resources_distributed: Record<ResourceType, number>;
  total_units_distributed: number;
  status: OperationStatus;
  completed_at: string;
  is_simulated: boolean;
}

export interface DashboardSummary {
  active_emergencies: number;
  affected_locations: number;
  highest_severity: SeverityLevel | null;
  available_vehicles: number;
  total_vehicles: number;
  total_resources_available: number;
  pending_deliveries: number;
  in_transit_deliveries: number;
  completed_operations: number;
  awaiting_approval_count: number;
  active_road_blockages: number;
  demo_mode: boolean;
}

export interface SimulationStatus {
  running: boolean;
  phase: string;
  step_index: number;
  total_steps: number;
  operation_id: string | null;
  blocked_road_simulated: boolean;
  message: string;
  is_simulated: boolean;
}

export type WeatherRiskLevel = "low" | "moderate" | "high" | "extreme";
export type WeatherDataSource = "live" | "cached" | "simulated";

export interface WeatherAssessment {
  location_id: string;
  location_name: string;
  coordinates: Coordinates;
  temperature_c: number;
  rainfall_mm_hr: number;
  forecast_6h_rainfall_mm: number;
  precipitation_prob_pct: number;
  wind_kmh: number;
  risk_level: WeatherRiskLevel;
  risk_trend: string;
  risk_reason: string;
  data_source: WeatherDataSource;
  updated_at: string;
}

export interface WeatherIntelligenceOutput {
  assessments: WeatherAssessment[];
  highest_risk: WeatherRiskLevel;
  data_source: WeatherDataSource;
  escalated_rainfall_multiplier: number;
  summary: string;
}

export interface DecisionExplanationItem {
  id: string;
  operation_id: string | null;
  situation_detected: string;
  data_considered: string[];
  agent_responsible: string;
  decision_made: string;
  reason: string;
  resulting_action: string;
  timestamp: string;
}

export interface DemoStageInfo {
  stage: number;
  code: string;
  title: string;
  subtitle: string;
  completed: boolean;
}

export interface DemoPresentationStatus {
  active: boolean;
  paused: boolean;
  current_stage: number;
  total_stages: number;
  stage_code: string;
  stage_title: string;
  stage_description: string;
  auto_advance: boolean;
  operation_id: string | null;
  what_if_active: boolean;
  rainfall_multiplier: number;
  stages: DemoStageInfo[];
}

export interface WhatIfDeltaItem {
  metric: string;
  before: string;
  after: string;
  reason: string;
}

export interface WhatIfResult {
  triggered_at: string;
  scenario_name: string;
  rainfall_multiplier: number;
  summary: string;
  changes: WhatIfDeltaItem[];
  updated_operation_id: string | null;
  is_simulated: boolean;
}

export interface ImpactSummary {
  operation_id: string | null;
  total_affected_locations: number;
  total_affected_population: number;
  resources_allocated: number;
  resources_requested: number;
  delivery_coverage_pct: number;
  vehicles_deployed: number;
  deliveries_completed: number;
  total_deliveries: number;
  optimized_distance_km: number;
  avg_eta_minutes: number;
  detours_avoided: number;
  is_simulated: boolean;
}

export interface AgentSummary {
  agent_key: AgentName;
  name: string;
  role: string;
  status: AgentStatus;
  assigned_task: string;
  latest_decision: string;
  resources_handled: number;
  completed_operations: number;
  last_updated: string | null;
}

export interface SimulationTimelineStep {
  step: number;
  code: string;
  label: string;
  status: "pending" | "active" | "completed";
  detail: string;
  timestamp: string | null;
}

export interface CustomSimulationRequest {
  disaster_type: DisasterType;
  location_name: string;
  coordinates: Coordinates;
  severity: SeverityLevel;
  affected_population: number;
  description?: string;
  simulate_road_blockage: boolean;
  auto_dispatch: boolean;
}

export interface SafeSettingsView {
  app_env: string;
  demo_mode: boolean;
  require_auth: boolean;
  gemini_configured: boolean;
  google_maps_configured: boolean;
  firebase_configured: boolean;
  weather_configured: boolean;
  ortools_active: boolean;
}

export interface OperationalStateSnapshot {
  summary: DashboardSummary;
  reports: EmergencyReport[];
  warehouses: Warehouse[];
  hospitals: Hospital[];
  shelters: EmergencyShelter[];
  vehicles: Vehicle[];
  road_blockages: RoadBlockage[];
  operations: ReliefPlan[];
  agent_activities: AgentActivityEvent[];
  agent_summaries: AgentSummary[];
  alerts: MonitoringAlert[];
  analytics: IncidentAnalyticsRecord[];
  simulation: SimulationStatus;
  simulation_timeline: SimulationTimelineStep[];
  weather: WeatherIntelligenceOutput | null;
  decision_explanations: DecisionExplanationItem[];
  demo: DemoPresentationStatus;
  what_if: WhatIfResult | null;
  impact: ImpactSummary;
}
