import React from "react";
import { Award, CheckCircle2, MapPin, Package, Route, Timer, Truck } from "lucide-react";
import type { ImpactSummary } from "../types/resqswarm";

interface FinalImpactDashboardProps {
  impact: ImpactSummary;
}

export const FinalImpactDashboard: React.FC<FinalImpactDashboardProps> = ({ impact }) => {
  const metrics = [
    { label: "Affected Locations", value: impact.total_affected_locations.toString(), sub: `${impact.total_affected_population.toLocaleString()} people`, icon: MapPin },
    { label: "Resources Allocated", value: impact.resources_allocated.toLocaleString(), sub: `of ${impact.resources_requested.toLocaleString()} requested`, icon: Package },
    { label: "Demand Coverage", value: `${impact.delivery_coverage_pct}%`, sub: "Priority-weighted match", icon: CheckCircle2 },
    { label: "Vehicles Deployed", value: impact.vehicles_deployed.toString(), sub: "Active relief fleet", icon: Truck },
    { label: "Deliveries Completed", value: `${impact.deliveries_completed}/${impact.total_deliveries}`, sub: "Verified drop-offs", icon: Award },
    { label: "OR-Tools Distance", value: `${impact.optimized_distance_km} km`, sub: `${impact.detours_avoided} detour(s)`, icon: Route },
    { label: "Avg ETA", value: `${impact.avg_eta_minutes} min`, sub: "Dispatch-to-drop time", icon: Timer },
  ];

  return (
    <section aria-label="Operation Impact Summary" className="cmd-panel p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
        <div className="flex items-center gap-2">
          <Award className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">
            Operation Impact Summary {impact.operation_id ? `— ${impact.operation_id}` : ""}
          </h2>
        </div>
        <span className="rounded border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 font-mono text-[10px] font-medium text-[#64748B]">
          Simulated Metrics
        </span>
      </div>

      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {metrics.map((m) => {
          const Icon = m.icon;
          return (
            <div key={m.label} className="cmd-subpanel p-2.5">
              <div className="flex items-center justify-between gap-1 text-[11px] text-[#64748B]">
                <span>{m.label}</span>
                <Icon className="h-3.5 w-3.5 text-[#2563EB]" aria-hidden="true" />
              </div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#172033]">{m.value}</div>
              <div className="text-[11px] text-[#64748B]">{m.sub}</div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
