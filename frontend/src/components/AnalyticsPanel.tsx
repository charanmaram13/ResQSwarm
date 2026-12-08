import React from "react";
import { BarChart3, Clock, CheckCircle2, Package } from "lucide-react";
import type { IncidentAnalyticsRecord, ReliefPlan } from "../types/resqswarm";

interface AnalyticsPanelProps {
  analytics: IncidentAnalyticsRecord[];
  operations: ReliefPlan[];
}

export const AnalyticsPanel: React.FC<AnalyticsPanelProps> = ({ analytics, operations }) => {
  const avgResponseTime =
    analytics.length > 0
      ? (analytics.reduce((sum, a) => sum + a.response_time_minutes, 0) / analytics.length).toFixed(1)
      : "0.0";

  const totalUnitsDistributed = analytics.reduce((sum, a) => sum + a.total_units_distributed, 0);
  const completedCount = analytics.filter((a) => a.status === "completed").length;
  const pendingCount = operations.filter(
    (o) => o.status !== "completed" && o.status !== "rejected"
  ).length;

  const maxUnits = Math.max(1, ...analytics.map((a) => a.total_units_distributed));

  return (
    <div className="space-y-4">
      <section className="grid gap-3 sm:grid-cols-3" aria-label="Analytics Summary">
        <div className="cmd-panel p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Average Response Time</span>
            <Clock className="h-4 w-4 text-[#2563EB]" />
          </div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-[#172033]">
            {avgResponseTime} min
          </div>
          <div className="mt-1 text-[11px] text-[#64748B]">Planning &amp; convoy dispatch cycle</div>
        </div>

        <div className="cmd-panel p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Resources Distributed</span>
            <Package className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-[#172033]">
            {totalUnitsDistributed.toLocaleString()}
          </div>
          <div className="mt-1 text-[11px] text-[#64748B]">Simulated historical &amp; active missions</div>
        </div>

        <div className="cmd-panel p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Completed vs Pending</span>
            <CheckCircle2 className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-[#172033]">
            {completedCount} / {pendingCount}
          </div>
          <div className="mt-1 text-[11px] text-[#64748B]">Resolved missions vs active queue</div>
        </div>
      </section>

      <section className="cmd-panel p-4" aria-label="Resources Distributed Chart">
        <div className="mb-4 flex items-center gap-2 border-b border-[#E5E7EB] pb-2.5">
          <BarChart3 className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">
            Resources Distributed per Incident (Simulated)
          </h2>
        </div>

        <div className="space-y-3">
          {analytics.map((rec) => {
            const pct = Math.max(8, Math.round((rec.total_units_distributed / maxUnits) * 100));
            return (
              <div key={rec.operation_id} className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-[#172033]">{rec.title}</span>
                  <span className="font-mono text-[#64748B]">
                    {rec.total_units_distributed.toLocaleString()} units · {rec.response_time_minutes} min
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full rounded-full bg-[#2563EB]"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section className="cmd-panel p-4" aria-label="Incident History Table">
        <h3 className="mb-3 border-b border-[#E5E7EB] pb-2.5 text-sm font-semibold text-[#172033]">
          Operations History
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E5E7EB] text-[11px] uppercase text-[#64748B]">
                <th className="py-2 pr-3">Operation ID</th>
                <th className="py-2 pr-3">Incident</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Zones / Pop</th>
                <th className="py-2 pr-3">Response Time</th>
                <th className="py-2 pr-3">Units Delivered</th>
                <th className="py-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5E7EB]">
              {analytics.map((rec) => (
                <tr key={rec.operation_id}>
                  <td className="py-2.5 pr-3 font-mono text-[#64748B]">{rec.operation_id}</td>
                  <td className="py-2.5 pr-3 font-medium text-[#172033]">{rec.title}</td>
                  <td className="py-2.5 pr-3 capitalize text-[#64748B]">{rec.disaster_type}</td>
                  <td className="py-2.5 pr-3 font-mono text-[#172033]">
                    {rec.locations_count} / {rec.total_affected_population.toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[#2563EB]">{rec.response_time_minutes} min</td>
                  <td className="py-2.5 pr-3 font-mono text-[#172033]">
                    {rec.total_units_distributed.toLocaleString()}
                  </td>
                  <td className="py-2.5 text-right">
                    <span className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-emerald-700">
                      {rec.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
