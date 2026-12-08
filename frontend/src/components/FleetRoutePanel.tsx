import React from "react";
import { AlertOctagon, Navigation, Route as RouteIcon, Truck } from "lucide-react";
import type { ReliefPlan, RoadBlockage, Vehicle } from "../types/resqswarm";
import { HumanApprovalCentre } from "./HumanApprovalCentre";

interface FleetRoutePanelProps {
  vehicles: Vehicle[];
  blockages: RoadBlockage[];
  operations: ReliefPlan[];
  activeOperation: ReliefPlan | null;
  operatorName: string;
  onSimulateBlockage: () => void;
  onApprove: (operationId: string, notes: string) => Promise<void>;
  onReject: (operationId: string, notes: string) => Promise<void>;
}

export const FleetRoutePanel: React.FC<FleetRoutePanelProps> = ({
  vehicles,
  blockages,
  operations,
  activeOperation,
  operatorName,
  onSimulateBlockage,
  onApprove,
  onReject,
}) => {
  const routes = activeOperation?.route_plan.routes || [];
  const schedule = activeOperation?.delivery_schedule || [];

  return (
    <div className="space-y-4">
      {/* Human Approval Gate when plans await confirmation */}
      <HumanApprovalCentre
        operations={operations}
        operatorName={operatorName}
        onApprove={onApprove}
        onReject={onReject}
      />

      {/* OR-Tools Route Optimization Results */}
      <section className="cmd-panel p-4" aria-label="OR-Tools Route Optimisation Results">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <RouteIcon className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#172033]">
              Logistics &amp; OR-Tools Route Optimisation
            </h2>
          </div>
          {activeOperation && (
            <button
              type="button"
              onClick={onSimulateBlockage}
              className="inline-flex items-center gap-1.5 rounded-md border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-100"
            >
              <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Simulate Road Blockage &amp; Recalculate</span>
            </button>
          )}
        </div>

        {activeOperation && (
          <div className="mb-3 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-[#172033]">
            <strong>Solver Status ({activeOperation.route_plan.solver_status}):</strong>{" "}
            {activeOperation.route_plan.reasoning}
          </div>
        )}

        {blockages.filter((b) => b.active).length > 0 && (
          <div className="mb-3 space-y-1.5">
            {blockages
              .filter((b) => b.active)
              .map((blk) => (
                <div
                  key={blk.id}
                  className="flex items-center justify-between rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
                >
                  <span>
                    <strong>Road Closure:</strong> {blk.name} — {blk.reason}
                  </span>
                  <span className="font-mono text-[10px] font-semibold uppercase text-red-700">
                    Detour Active
                  </span>
                </div>
              ))}
          </div>
        )}

        {routes.length === 0 ? (
          <div className="rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
            No routes planned yet. Submit an incident or start a simulation to compute OR-Tools routes.
          </div>
        ) : (
          <div className="space-y-2.5">
            {routes.map((rt, idx) => {
              const sched = schedule[idx];
              const progress = sched?.progress_pct ?? rt.progress_pct;
              return (
                <div key={rt.route_id} className="cmd-subpanel p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Navigation
                        className={`h-4 w-4 ${rt.avoids_blockages.length ? "text-amber-600" : "text-[#2563EB]"}`}
                      />
                      <span className="font-mono text-xs font-semibold text-[#172033]">
                        {rt.route_id}
                      </span>
                      <span className="text-xs text-[#172033]">
                        {rt.vehicle_callsign}: {rt.origin_name.split(" (")[0]} &rarr; {rt.destination_name}
                      </span>
                      <span className="rounded border border-[#E5E7EB] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#64748B]">
                        Priority #{rt.priority_rank}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 font-mono text-[11px]">
                      <span className="text-[#172033]">{rt.total_distance_km} km</span>
                      <span className="text-[#64748B]">|</span>
                      <span className="text-[#2563EB]">ETA {rt.estimated_duration_min} min</span>
                      {rt.avoids_blockages.length > 0 && (
                        <span className="rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700">
                          REROUTED
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Delivery Progress */}
                  <div className="mt-2.5">
                    <div className="mb-1 flex justify-between text-[11px] text-[#64748B]">
                      <span>Status: {(sched?.status || rt.status).replace("_", " ").toUpperCase()}</span>
                      <span className="font-mono">{progress}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full transition-all duration-300 ${
                          progress >= 100
                            ? "bg-emerald-600"
                            : rt.avoids_blockages.length
                            ? "bg-amber-500"
                            : "bg-[#2563EB]"
                        }`}
                        style={{ width: `${Math.min(100, progress)}%` }}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Fleet Capacity & Status */}
      <section className="cmd-panel p-4" aria-label="Fleet Availability and Capacity">
        <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <Truck className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-[#172033]">Fleet Capacity &amp; Readiness</h3>
          </div>
          <span className="text-xs text-[#64748B]">
            {vehicles.filter((v) => v.status === "available").length}/{vehicles.length} available
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {vehicles.map((veh) => (
            <div key={veh.id} className="cmd-subpanel p-3">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-[#172033]">
                  {veh.callsign}
                </span>
                <span
                  className={`rounded border px-2 py-0.5 font-mono text-[10px] uppercase ${
                    veh.status === "available"
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-blue-200 bg-blue-50 text-[#2563EB]"
                  }`}
                >
                  {veh.status.replace("_", " ")}
                </span>
              </div>
              <div className="mt-1 text-xs capitalize text-[#64748B]">
                {veh.vehicle_type.replace(/_/g, " ")}
              </div>
              <div className="mt-2 flex items-center justify-between text-[11px] text-[#64748B]">
                <span>Capacity: {veh.capacity_units.toLocaleString()} units</span>
                <span>{veh.speed_kmh} km/h</span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
