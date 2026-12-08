import React, { useState } from "react";
import {
  CheckCircle2,
  CloudLightning,
  Play,
  PlayCircle,
  RotateCcw,
} from "lucide-react";
import type {
  CustomSimulationRequest,
  DisasterType,
  OperationalStateSnapshot,
  SeverityLevel,
} from "../types/resqswarm";
import { DisasterMap } from "./DisasterMap";

interface SimulationCentreProps {
  state: OperationalStateSnapshot;
  onRunCustomSimulation: (payload: CustomSimulationRequest) => Promise<void>;
  onStartMultiZoneFloodDemo: () => Promise<void>;
  onTriggerWhatIf: () => Promise<void>;
  onReset: () => Promise<void>;
}

const SIM_LOCATIONS = [
  { label: "Velachery Low-Lying Basin", lat: 12.9815, lng: 80.218 },
  { label: "Mudichur Riverfront Settlement", lat: 12.912, lng: 80.068 },
  { label: "North Harbour Industrial Ward", lat: 13.128, lng: 80.278 },
  { label: "Adyar Estuary Ward", lat: 13.0012, lng: 80.2565 },
];

export const SimulationCentre: React.FC<SimulationCentreProps> = ({
  state,
  onRunCustomSimulation,
  onStartMultiZoneFloodDemo,
  onTriggerWhatIf,
  onReset,
}) => {
  const [disasterType, setDisasterType] = useState<DisasterType>("flood");
  const [locationName, setLocationName] = useState(SIM_LOCATIONS[0].label);
  const [lat, setLat] = useState(SIM_LOCATIONS[0].lat);
  const [lng, setLng] = useState(SIM_LOCATIONS[0].lng);
  const [severity, setSeverity] = useState<SeverityLevel>("critical");
  const [affectedPopulationInput, setAffectedPopulationInput] = useState("4200");
  const [simulateBlockage, setSimulateBlockage] = useState(true);
  const [autoDispatch, setAutoDispatch] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runAction = async (fn: () => Promise<void>, fallbackMsg: string) => {
    setError(null);
    setRunning(true);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : fallbackMsg);
    } finally {
      setRunning(false);
    }
  };

  const activeOp =
    state.operations.length > 0 ? state.operations[state.operations.length - 1] : null;

  const handleSelectPreset = (label: string) => {
    setLocationName(label);
    const match = SIM_LOCATIONS.find((l) => l.label === label);
    if (match) {
      setLat(match.lat);
      setLng(match.lng);
    }
  };

  const handleTrigger = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsedPop = Math.min(1000000, Math.max(10, Number(affectedPopulationInput) || 100));
    setAffectedPopulationInput(String(parsedPop));
    await runAction(
      () =>
        onRunCustomSimulation({
          disaster_type: disasterType,
          location_name: locationName,
          coordinates: { lat, lng },
          severity,
          affected_population: parsedPop,
          simulate_road_blockage: simulateBlockage,
          auto_dispatch: autoDispatch,
        }),
      "Simulation failed"
    );
  };

  return (
    <div className="space-y-4">
      {/* Top Scenario Controls + Timeline */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Configure & Trigger Simulation */}
        <form
          onSubmit={handleTrigger}
          className="cmd-panel space-y-3 p-4 lg:col-span-5"
          aria-label="Configure Emergency Simulation"
        >
          <div className="flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
            <div className="flex items-center gap-2">
              <PlayCircle className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-[#172033]">Simulation Centre</h2>
            </div>
            <span className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-[#2563EB]">
              End-to-End PSO2 Demo
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="sim-disaster" className="mb-1 block text-xs font-medium text-[#172033]">
                1. Select Disaster
              </label>
              <select
                id="sim-disaster"
                value={disasterType}
                onChange={(e) => setDisasterType(e.target.value as DisasterType)}
                className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
              >
                <option value="flood">Severe Flood</option>
                <option value="earthquake">Earthquake</option>
                <option value="cyclone">Coastal Cyclone</option>
                <option value="landslide">Landslide</option>
                <option value="wildfire">Wildfire</option>
                <option value="infrastructure_collapse">Infrastructure Collapse</option>
              </select>
            </div>

            <div>
              <label htmlFor="sim-severity" className="mb-1 block text-xs font-medium text-[#172033]">
                3. Set Severity
              </label>
              <select
                id="sim-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
              >
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="moderate">Moderate</option>
                <option value="low">Low</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="sim-location" className="mb-1 block text-xs font-medium text-[#172033]">
                2. Select Location
              </label>
              <select
                id="sim-location"
                value={locationName}
                onChange={(e) => handleSelectPreset(e.target.value)}
                className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
              >
                {SIM_LOCATIONS.map((l) => (
                  <option key={l.label} value={l.label}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="sim-pop" className="mb-1 block text-xs font-medium text-[#172033]">
                Affected Population
              </label>
              <input
                id="sim-pop"
                type="number"
                min={10}
                max={1000000}
                value={affectedPopulationInput}
                onChange={(e) => setAffectedPopulationInput(e.target.value)}
                onBlur={() => {
                  const clamped = Math.min(1000000, Math.max(10, Number(affectedPopulationInput) || 100));
                  setAffectedPopulationInput(String(clamped));
                }}
                className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
              />
            </div>
          </div>

          <div className="space-y-1.5 rounded-md border border-[#E5E7EB] bg-[#F8FAFC] p-2.5 text-xs">
            <label className="flex items-center gap-2 text-[#172033]">
              <input
                type="checkbox"
                checked={simulateBlockage}
                onChange={(e) => setSimulateBlockage(e.target.checked)}
                className="rounded border-[#E5E7EB] text-[#2563EB]"
              />
              <span>Simulate road blockage &amp; dynamic OR-Tools rerouting</span>
            </label>
            <label className="flex items-center gap-2 text-[#172033]">
              <input
                type="checkbox"
                checked={autoDispatch}
                onChange={(e) => setAutoDispatch(e.target.checked)}
                className="rounded border-[#E5E7EB] text-[#2563EB]"
              />
              <span>Auto-execute dispatch &amp; delivery resolution (uncheck to manually approve)</span>
            </label>
          </div>

          {error && (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          <div className="flex flex-wrap gap-2 pt-1">
            <button
              type="submit"
              disabled={running}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{running ? "Running Workflow..." : "Trigger Simulation"}</span>
            </button>
            <button
              type="button"
              onClick={() => void runAction(onReset, "Failed to reset simulation")}
              disabled={running}
              className="inline-flex items-center gap-1 rounded-md border border-[#E5E7EB] bg-white px-3 py-2 text-xs font-medium text-[#172033] hover:bg-[#F8FAFC] disabled:opacity-60"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset</span>
            </button>
          </div>

          <div className="flex flex-wrap gap-2 border-t border-[#E5E7EB] pt-2.5">
            <button
              type="button"
              onClick={() => void runAction(onStartMultiZoneFloodDemo, "Failed to start flood demo")}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1.5 text-[11px] font-medium text-[#172033] hover:bg-slate-100 disabled:opacity-60"
            >
              Run 3-Location Flood Demo
            </button>
            <button
              type="button"
              onClick={() => void runAction(onTriggerWhatIf, "Failed to trigger What-If escalation")}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-60"
            >
              <CloudLightning className="h-3.5 w-3.5" />
              <span>What-If Flood Escalation</span>
            </button>
          </div>
        </form>

        {/* 8-Step Simulation Timeline */}
        <section className="cmd-panel p-4 lg:col-span-7" aria-label="Simulation Workflow Timeline">
          <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
            <h3 className="text-sm font-semibold text-[#172033]">
              Simulation Workflow Timeline
            </h3>
            <span className="text-xs text-[#64748B]">
              Disaster Detection &rarr; Resolution
            </span>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            {state.simulation_timeline.map((step) => {
              const isDone = step.status === "completed";
              const isActive = step.status === "active";
              return (
                <div
                  key={step.step}
                  className={`rounded-md border p-2.5 text-xs ${
                    isDone
                      ? "border-emerald-200 bg-emerald-50"
                      : isActive
                      ? "border-blue-200 bg-blue-50"
                      : "border-[#E5E7EB] bg-[#F8FAFC]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold text-[#64748B]">
                      STEP 0{step.step}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 font-mono text-[10px] font-semibold uppercase ${
                        isDone
                          ? "text-emerald-700"
                          : isActive
                          ? "text-[#2563EB]"
                          : "text-[#64748B]"
                      }`}
                    >
                      {isDone && <CheckCircle2 className="h-3 w-3" />}
                      {step.status}
                    </span>
                  </div>
                  <div className="mt-1 font-semibold text-[#172033]">{step.label}</div>
                  {step.detail && (
                    <p className="mt-0.5 text-[11px] text-[#64748B]">{step.detail}</p>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </div>

      {/* Live Map + Operational Changes */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <DisasterMap
            reports={state.reports}
            warehouses={state.warehouses}
            hospitals={state.hospitals}
            shelters={state.shelters}
            vehicles={state.vehicles}
            blockages={state.road_blockages}
            weatherAssessments={state.weather?.assessments || []}
            activeOperation={activeOp}
            compact
          />
        </div>

        <section className="cmd-panel p-4 lg:col-span-5" aria-label="Simulation Operational Output">
          <h3 className="mb-3 border-b border-[#E5E7EB] pb-2.5 text-sm font-semibold text-[#172033]">
            Live Operational State Changes
          </h3>

          {!activeOp ? (
            <p className="text-xs text-[#64748B]">
              Trigger a simulation above to observe resource allocations, OR-Tools route metrics,
              and agent decisions update in real time.
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="cmd-subpanel p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#172033]">{activeOp.title}</span>
                  <span className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-[10px] uppercase text-[#2563EB]">
                    {activeOp.status.replace("_", " ")}
                  </span>
                </div>
                <p className="mt-1.5 text-[#64748B]">{activeOp.explanation}</p>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div className="cmd-subpanel p-2.5">
                  <div className="text-[11px] text-[#64748B]">Resources Assigned</div>
                  <div className="mt-0.5 font-mono text-base font-semibold text-[#172033]">
                    {activeOp.resource_plan.total_units_allocated.toLocaleString()} units
                  </div>
                </div>
                <div className="cmd-subpanel p-2.5">
                  <div className="text-[11px] text-[#64748B]">OR-Tools Route Total</div>
                  <div className="mt-0.5 font-mono text-base font-semibold text-[#172033]">
                    {activeOp.route_plan.total_distance_km} km · {activeOp.route_plan.total_estimated_duration_min}m
                  </div>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-[11px] font-semibold uppercase text-[#64748B]">
                  Recent Agent Actions
                </div>
                {[...state.agent_activities]
                  .reverse()
                  .slice(0, 4)
                  .map((ev) => (
                    <div key={ev.id} className="cmd-subpanel p-2 text-[11px]">
                      <span className="font-semibold text-[#2563EB]">{ev.display_name}:</span>{" "}
                      <span className="text-[#172033]">{ev.task}</span>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
