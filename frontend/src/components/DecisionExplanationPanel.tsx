import React from "react";
import { ArrowRight, GitBranch } from "lucide-react";
import type { DecisionExplanationItem } from "../types/resqswarm";

interface DecisionExplanationPanelProps {
  decisions: DecisionExplanationItem[];
  showEmptyState?: boolean;
}

export const DecisionExplanationPanel: React.FC<DecisionExplanationPanelProps> = ({
  decisions,
  showEmptyState = false,
}) => {
  if (decisions.length === 0 && !showEmptyState) return null;

  return (
    <section className="cmd-panel p-4" aria-label="Swarm Decision Trace">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
        <div className="flex items-center gap-2">
          <GitBranch className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">
            Swarm Decision Trace &amp; Inter-Agent Handoffs
          </h2>
        </div>
        <span className="text-xs text-[#64748B]">
          Sequential decisions grounded in validated agent &amp; OR-Tools outputs
        </span>
      </div>

      {decisions.length === 0 ? (
        <div className="rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-6 text-center text-xs text-[#64748B]">
          No decision trace recorded yet. Create an incident or run a scenario in Simulation Centre to inspect inter-agent decisions.
        </div>
      ) : (
        <div className="grid gap-3 lg:grid-cols-2">
          {decisions.map((dec, idx) => (
            <article key={dec.id} className="cmd-subpanel flex flex-col justify-between p-3 text-xs">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-[#2563EB] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                      STEP 0{idx + 1}
                    </span>
                    <span className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#2563EB]">
                      {dec.agent_responsible}
                    </span>
                  </div>
                  {dec.operation_id && (
                    <span className="font-mono text-[10px] text-[#64748B]">{dec.operation_id}</span>
                  )}
                </div>

                <div>
                  <span className="font-medium text-[#64748B]">Situation: </span>
                  <span className="text-[#172033]">{dec.situation_detected}</span>
                </div>

                <div className="flex flex-wrap gap-1">
                  {dec.data_considered.map((d, dIdx) => (
                    <span
                      key={dIdx}
                      className="rounded border border-[#E5E7EB] bg-white px-2 py-0.5 font-mono text-[10px] text-[#64748B]"
                    >
                      {d}
                    </span>
                  ))}
                </div>

                <div>
                  <span className="font-medium text-emerald-700">Decision: </span>
                  <span className="font-semibold text-[#172033]">{dec.decision_made}</span>
                </div>

                <p className="text-[#64748B]">{dec.reason}</p>
              </div>

              <div className="mt-2 flex items-center gap-1.5 border-t border-[#E5E7EB] pt-2 text-[11px] text-[#172033]">
                <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#2563EB]" />
                <span>{dec.resulting_action}</span>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
};
