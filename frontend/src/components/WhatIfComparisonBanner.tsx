import React from "react";
import { ArrowRight, CloudLightning } from "lucide-react";
import type { WhatIfResult } from "../types/resqswarm";

interface WhatIfComparisonBannerProps {
  whatIf: WhatIfResult;
  onReviewUpdatedPlan: () => void;
}

export const WhatIfComparisonBanner: React.FC<WhatIfComparisonBannerProps> = ({
  whatIf,
  onReviewUpdatedPlan,
}) => {
  return (
    <section
      aria-label="What-If Escalation Comparison"
      className="cmd-panel border-amber-300 bg-white p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
        <div className="flex items-center gap-2">
          <CloudLightning className="h-4 w-4 text-amber-600" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">{whatIf.scenario_name}</h2>
          <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-800">
            SIMULATED STRESS TEST
          </span>
        </div>
        <button
          type="button"
          onClick={onReviewUpdatedPlan}
          className="rounded-md bg-[#2563EB] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
        >
          Review Updated Plan
        </button>
      </div>

      <p className="mt-2 text-xs text-[#64748B]">{whatIf.summary}</p>

      <div className="mt-3 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
        {whatIf.changes.map((chg, idx) => (
          <div key={idx} className="cmd-subpanel p-3 text-xs">
            <div className="font-semibold text-[#172033]">{chg.metric}</div>
            <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
              <span className="text-[#64748B] line-through">{chg.before}</span>
              <ArrowRight className="h-3 w-3 text-[#2563EB]" />
              <span className="font-semibold text-red-700">{chg.after}</span>
            </div>
            <p className="mt-1 text-[11px] text-[#64748B]">{chg.reason}</p>
          </div>
        ))}
      </div>
    </section>
  );
};
