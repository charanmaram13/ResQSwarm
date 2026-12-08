import React from "react";
import { AlertCircle, CheckCircle2, Package, Truck, Warehouse as WarehouseIcon } from "lucide-react";
import type { ReliefPlan, ResourceType, Vehicle, Warehouse } from "../types/resqswarm";

interface ResourceAllocationCentreProps {
  warehouses: Warehouse[];
  vehicles: Vehicle[];
  activeOperation: ReliefPlan | null;
}

const RESOURCE_LABELS: Record<ResourceType, string> = {
  water_liters: "Drinking Water (L)",
  food_kits: "Food Kits",
  medical_kits: "Medical Supplies",
  blankets: "Emergency Blankets",
  rescue_equipment: "Rescue Equipment",
};

export const ResourceAllocationCentre: React.FC<ResourceAllocationCentreProps> = ({
  warehouses,
  vehicles,
  activeOperation,
}) => {
  const plan = activeOperation?.resource_plan;

  return (
    <div className="space-y-4">
      {/* Warehouse Stock Overview */}
      <section className="cmd-panel p-4" aria-label="Resource Inventory Across Warehouses">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <WarehouseIcon className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#172033]">
              Regional Relief Inventory (Food, Water, Medical, Rescue Gear)
            </h2>
          </div>
          <span className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
            <CheckCircle2 className="h-3 w-3" /> Zero Over-Allocation Enforced
          </span>
        </div>

        <div className="grid gap-3 md:grid-cols-3">
          {warehouses.map((wh) => (
            <div key={wh.id} className="cmd-subpanel p-3.5">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-[#172033]">{wh.name}</h3>
                <span className="font-mono text-[10px] text-[#64748B]">{wh.id}</span>
              </div>
              <div className="mt-2.5 space-y-1.5">
                {(Object.keys(RESOURCE_LABELS) as ResourceType[]).map((rt) => (
                  <div key={rt} className="flex items-center justify-between text-xs">
                    <span className="text-[#64748B]">{RESOURCE_LABELS[rt]}</span>
                    <span className="font-mono font-semibold text-[#172033]">
                      {(wh.inventory[rt] ?? 0).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Emergency Vehicles Inventory */}
      <section className="cmd-panel p-4" aria-label="Emergency Vehicles Availability">
        <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <Truck className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-[#172033]">
              Emergency Vehicles ({vehicles.filter((v) => v.status === "available").length}/
              {vehicles.length} Available)
            </h3>
          </div>
        </div>
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {vehicles.map((v) => (
            <div key={v.id} className="cmd-subpanel flex items-center justify-between p-2.5 text-xs">
              <div>
                <div className="font-mono font-semibold text-[#172033]">{v.callsign}</div>
                <div className="capitalize text-[11px] text-[#64748B]">
                  {v.vehicle_type.replace(/_/g, " ")} · Cap {v.capacity_units}
                </div>
              </div>
              <span
                className={`rounded border px-2 py-0.5 font-mono text-[10px] uppercase ${
                  v.status === "available"
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-blue-200 bg-blue-50 text-[#2563EB]"
                }`}
              >
                {v.status.replace("_", " ")}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* Allocation Decisions & Explanations */}
      <div className="grid gap-4 lg:grid-cols-12">
        <section className="cmd-panel p-4 lg:col-span-8" aria-label="Resource Allocation Decisions">
          <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-[#172033]">
                Resource Allocation Decisions &amp; Justification
              </h3>
            </div>
            {plan && (
              <span className="font-mono text-xs font-semibold text-[#2563EB]">
                {plan.total_units_allocated.toLocaleString()} units assigned
              </span>
            )}
          </div>

          {!plan || plan.allocations.length === 0 ? (
            <div className="rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
              No active resource allocations yet. Create an incident or launch a simulation.
            </div>
          ) : (
            <>
              <p className="mb-3 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-[#172033]">
                <strong>Allocation Logic:</strong> {plan.reasoning}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E5E7EB] text-[11px] uppercase text-[#64748B]">
                      <th className="py-2 pr-3">Priority</th>
                      <th className="py-2 pr-3">Incident Zone</th>
                      <th className="py-2 pr-3">Nearest Source Hub</th>
                      <th className="py-2 pr-3">Water / Food / Med / Blk / Gear</th>
                      <th className="py-2 text-right">Coverage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E5E7EB]">
                    {plan.allocations.map((alloc, i) => (
                      <tr key={`${alloc.location_id}-${alloc.warehouse_id}-${i}`}>
                        <td className="py-2.5 pr-3 font-mono font-semibold text-[#2563EB]">
                          #{alloc.priority_rank}
                        </td>
                        <td className="py-2.5 pr-3 font-medium text-[#172033]">
                          {alloc.location_name}
                        </td>
                        <td className="py-2.5 pr-3 text-[#64748B]">
                          {alloc.warehouse_name.split(" (")[0]}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-[11px] text-[#172033]">
                          {alloc.allocated.water_liters}L / {alloc.allocated.food_kits} /{" "}
                          {alloc.allocated.medical_kits} / {alloc.allocated.blankets} /{" "}
                          {alloc.allocated.rescue_equipment}
                        </td>
                        <td className="py-2.5 text-right font-mono font-semibold text-emerald-700">
                          {alloc.fulfillment_pct}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>

        <section className="cmd-panel p-4 lg:col-span-4" aria-label="Resource Shortages">
          <div className="mb-3 flex items-center gap-2 border-b border-[#E5E7EB] pb-2.5">
            <AlertCircle className="h-4 w-4 text-amber-600" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-[#172033]">Shortages &amp; Constraints</h3>
          </div>

          {!plan ? (
            <p className="text-xs text-[#64748B]">No active allocation assessment.</p>
          ) : plan.shortages.length === 0 && plan.warnings.length === 0 ? (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              All requested supply quantities are covered by available depot inventory.
            </div>
          ) : (
            <div className="space-y-2">
              {plan.shortages.map((s, idx) => (
                <div
                  key={idx}
                  className="rounded-md border border-red-200 bg-red-50 p-2.5 text-xs"
                >
                  <div className="font-semibold text-red-800">{s.location_name}</div>
                  <div className="mt-0.5 text-red-700">
                    Shortfall of{" "}
                    <span className="font-mono font-semibold">{s.shortfall_units}</span> units of{" "}
                    {RESOURCE_LABELS[s.resource]}
                  </div>
                </div>
              ))}
              {plan.warnings.map((w, idx) => (
                <div
                  key={idx}
                  className="rounded-md border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800"
                >
                  {w}
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
