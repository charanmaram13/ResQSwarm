import React from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CloudLightning,
  Pause,
  Play,
  Presentation,
  RotateCcw,
} from "lucide-react";
import type { DemoPresentationStatus } from "../types/resqswarm";

interface PresentationControlPanelProps {
  demo: DemoPresentationStatus;
  whatIfBusy: boolean;
  onStartDemo: () => void;
  onPauseDemo: () => void;
  onResumeDemo: () => void;
  onPrevStage: () => void;
  onNextStage: () => void;
  onResetDemo: () => void;
  onTriggerWhatIf: () => void;
}

export const PresentationControlPanel: React.FC<PresentationControlPanelProps> = ({
  demo,
  whatIfBusy,
  onStartDemo,
  onPauseDemo,
  onResumeDemo,
  onPrevStage,
  onNextStage,
  onResetDemo,
  onTriggerWhatIf,
}) => {
  return (
    <section
      aria-label="Guided Demo Controls"
      className="cmd-panel border-blue-200 bg-white p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md border border-blue-200 bg-blue-50 text-[#2563EB]">
            <Presentation className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#2563EB]">
                Guided Scenario
              </span>
              {demo.active && (
                <span className="rounded border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 font-mono text-[10px] text-[#64748B]">
                  Stage {demo.current_stage} of {demo.total_stages}
                  {demo.paused ? " · PAUSED" : ""}
                </span>
              )}
            </div>
            <h2 className="text-sm font-semibold text-[#172033]">{demo.stage_title}</h2>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!demo.active ? (
            <button
              type="button"
              onClick={onStartDemo}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#2563EB] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Start Demo</span>
            </button>
          ) : demo.paused ? (
            <button
              type="button"
              onClick={onResumeDemo}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#2563EB] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Resume Demo</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={onPauseDemo}
              className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
            >
              <Pause className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Pause Demo</span>
            </button>
          )}

          <button
            type="button"
            onClick={onPrevStage}
            disabled={!demo.active || demo.current_stage <= 1}
            className="inline-flex items-center gap-1 rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] hover:bg-[#F8FAFC] disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Previous</span>
          </button>

          <button
            type="button"
            onClick={onNextStage}
            disabled={demo.active && demo.current_stage >= 7}
            className="inline-flex items-center gap-1 rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] hover:bg-[#F8FAFC] disabled:opacity-40"
          >
            <span>Next</span>
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={onResetDemo}
            className="inline-flex items-center gap-1 rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] hover:bg-[#F8FAFC]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Reset</span>
          </button>

          <button
            type="button"
            onClick={onTriggerWhatIf}
            disabled={whatIfBusy}
            className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
          >
            <CloudLightning className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{whatIfBusy ? "Recalculating..." : "What-If Escalation"}</span>
          </button>
        </div>
      </div>

      <p className="mt-2 text-xs text-[#64748B]">{demo.stage_description}</p>

      <div className="mt-3 grid grid-cols-2 gap-1.5 sm:grid-cols-4 lg:grid-cols-7">
        {demo.stages.map((st) => {
          const isCurrent = demo.active && demo.current_stage === st.stage;
          const isDone = st.completed && !isCurrent;
          return (
            <div
              key={st.stage}
              className={`rounded-md border px-2.5 py-2 text-[11px] ${
                isCurrent
                  ? "border-[#2563EB] bg-blue-50 text-[#172033]"
                  : isDone
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-[#E5E7EB] bg-[#F8FAFC] text-[#64748B]"
              }`}
            >
              <div className="flex items-center justify-between font-mono text-[10px]">
                <span>STAGE {st.stage}</span>
                {isDone && <CheckCircle2 className="h-3 w-3 text-emerald-600" />}
              </div>
              <div className="mt-0.5 truncate font-semibold">{st.title}</div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
