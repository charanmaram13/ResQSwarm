import React from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Package,
  Truck,
  Clock,
} from "lucide-react";
import type { DashboardSummary, EmergencyReport } from "../types/resqswarm";

interface CommandKPIsProps {
  summary: DashboardSummary;
  reports: EmergencyReport[];
  completedDeliveriesCount: number;
}

export const CommandKPIs: React.FC<CommandKPIsProps> = ({
  summary,
  reports,
  completedDeliveriesCount,
}) => {
  const criticalCount = reports.filter(
    (r) => r.severity === "critical" && r.status !== "resolved"
  ).length;
  const activeUnits = summary.total_vehicles - summary.available_vehicles;

  const cards = [
    {
      label: "Active Emergencies",
      value: summary.active_emergencies.toString(),
      sub: `${summary.affected_locations} affected zone(s)`,
      icon: AlertTriangle,
      badgeCls: summary.active_emergencies > 0 ? "text-amber-700 bg-amber-50" : "text-[#64748B] bg-[#F8FAFC]",
    },
    {
      label: "Critical Incidents",
      value: criticalCount.toString(),
      sub: summary.highest_severity
        ? `Peak: ${summary.highest_severity.toUpperCase()}`
        : "No critical alerts",
      icon: AlertCircle,
      badgeCls: criticalCount > 0 ? "text-red-700 bg-red-50" : "text-[#64748B] bg-[#F8FAFC]",
    },
    {
      label: "Available Resources",
      value: summary.total_resources_available.toLocaleString(),
      sub: "Units across regional depots",
      icon: Package,
      badgeCls: "text-[#2563EB] bg-blue-50",
    },
    {
      label: "Active Response Units",
      value: `${activeUnits}/${summary.total_vehicles}`,
      sub: `${summary.available_vehicles} ready at depot`,
      icon: Truck,
      badgeCls: "text-[#2563EB] bg-blue-50",
    },
    {
      label: "Deliveries in Progress",
      value: (summary.in_transit_deliveries + summary.pending_deliveries).toString(),
      sub: `${summary.in_transit_deliveries} en-route · ${summary.pending_deliveries} staged`,
      icon: Clock,
      badgeCls: "text-amber-700 bg-amber-50",
    },
    {
      label: "Successful Deliveries",
      value: completedDeliveriesCount.toString(),
      sub: `${summary.completed_operations} resolved mission(s)`,
      icon: CheckCircle2,
      badgeCls: "text-emerald-700 bg-emerald-50",
    },
  ];

  return (
    <section
      aria-label="Overview Metrics"
      className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6"
    >
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div key={card.label} className="cmd-panel px-3.5 py-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-medium text-[#64748B]">{card.label}</span>
              <span className={`rounded p-1 ${card.badgeCls}`}>
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            </div>
            <div className="mt-1.5 font-mono text-xl font-semibold text-[#172033]">
              {card.value}
            </div>
            <div className="mt-0.5 truncate text-[11px] text-[#64748B]">{card.sub}</div>
          </div>
        );
      })}
    </section>
  );
};
