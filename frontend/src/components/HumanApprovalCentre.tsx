import React, { useState } from "react";
import { CheckCircle2, ShieldCheck, XCircle, AlertTriangle } from "lucide-react";
import type { ReliefPlan } from "../types/resqswarm";

interface HumanApprovalCentreProps {
  operations: ReliefPlan[];
  operatorName: string;
  onApprove: (operationId: string, notes: string) => Promise<void>;
  onReject: (operationId: string, notes: string) => Promise<void>;
}

export const HumanApprovalCentre: React.FC<HumanApprovalCentreProps> = ({
  operations,
  operatorName,
  onApprove,
  onReject,
}) => {
  const [notesByOp, setNotesByOp] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pendingOps = operations.filter((op) => op.status === "awaiting_approval");

  const handleAction = async (opId: string, action: "approve" | "reject") => {
    setError(null);
    setBusyId(opId);
    const opNotes = notesByOp[opId] || "";
    try {
      if (action === "approve") {
        await onApprove(opId, opNotes);
      } else {
        await onReject(opId, opNotes || "Rejected by command supervisor");
      }
      setNotesByOp((prev) => {
        const next = { ...prev };
        delete next[opId];
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit decision");
    } finally {
      setBusyId(null);
    }
  };

  if (pendingOps.length === 0) {
    return null;
  }

  return (
    <div className="space-y-3">
      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {pendingOps.map((plan) => (
        <section
          key={plan.operation_id}
          className="cmd-panel space-y-3 border-amber-300 bg-white p-4"
          aria-label={`Dispatch approval required for ${plan.operation_id}`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-amber-600" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-[#172033]">
                Dispatch Approval Required — {plan.title}
              </h2>
            </div>
            <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-amber-800">
              {plan.operation_id} · Awaiting Human Sign-Off
            </span>
          </div>

          <p className="rounded-md border border-[#E5E7EB] bg-[#F8FAFC] p-3 text-xs text-[#172033]">
            {plan.explanation}
          </p>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#E5E7EB] text-[11px] uppercase text-[#64748B]">
                  <th className="py-1.5 pr-3">Priority</th>
                  <th className="py-1.5 pr-3">Location</th>
                  <th className="py-1.5 pr-3">Vehicle</th>
                  <th className="py-1.5 pr-3">Supplies</th>
                  <th className="py-1.5 text-right">Route / ETA</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E7EB]">
                {plan.delivery_schedule.map((item) => (
                  <tr key={item.delivery_id}>
                    <td className="py-2 pr-3 font-mono font-semibold text-[#2563EB]">
                      #{item.priority_rank}
                    </td>
                    <td className="py-2 pr-3 font-medium text-[#172033]">{item.location_name}</td>
                    <td className="py-2 pr-3 font-mono text-[#172033]">{item.vehicle_callsign}</td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-[#64748B]">
                      {item.resources.water_liters ?? 0}L H2O · {item.resources.food_kits ?? 0} Food ·{" "}
                      {item.resources.medical_kits ?? 0} Med
                    </td>
                    <td className="py-2 text-right font-mono text-[#172033]">
                      {item.distance_km} km · {item.eta_minutes}m
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {plan.resource_plan.shortages.length > 0 && (
            <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>
                {plan.resource_plan.shortages.length} shortage item(s) detected; priority zones covered first.
              </span>
            </div>
          )}

          <div className="flex flex-col gap-2.5 border-t border-[#E5E7EB] pt-3 sm:flex-row sm:items-center sm:justify-between">
            <input
              type="text"
              value={notesByOp[plan.operation_id] || ""}
              onChange={(e) =>
                setNotesByOp((prev) => ({ ...prev, [plan.operation_id]: e.target.value }))
              }
              placeholder={`Authorization notes as ${operatorName} (optional)...`}
              aria-label="Supervisor notes"
              className="flex-1 rounded-md border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={busyId === plan.operation_id}
                onClick={() => handleAction(plan.operation_id, "reject")}
                className="inline-flex items-center gap-1.5 rounded-md border border-red-200 bg-red-50 px-3.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Reject</span>
              </button>
              <button
                type="button"
                disabled={busyId === plan.operation_id}
                onClick={() => handleAction(plan.operation_id, "approve")}
                className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Approve &amp; Dispatch</span>
              </button>
            </div>
          </div>
        </section>
      ))}
    </div>
  );
};
