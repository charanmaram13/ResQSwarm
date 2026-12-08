import React from "react";
import { ArrowDown, Cpu, Layers } from "lucide-react";

interface ArchitectureViewProps {
  serviceHealth: Record<string, string>;
}

const ARCHITECTURE_STEPS: {
  title: string;
  description: string;
  tech: string[];
  accent: string;
}[] = [
  {
    title: "Emergency Reports",
    description:
      "Field dispatches & simulated incident reports validated with Pydantic schemas and sanitization.",
    tech: ["React & TypeScript", "FastAPI", "Pydantic v2"],
    accent: "border-red-200 bg-red-50/50",
  },
  {
    title: "Disaster Detection & Orchestration",
    description:
      "Ingests hazard signals, deduplicates zones, and coordinates specialized agents over WebSockets.",
    tech: ["FastAPI", "AsyncIO", "WebSockets"],
    accent: "border-blue-200 bg-blue-50/50",
  },
  {
    title: "Incident Assessment & Weather Intelligence",
    description:
      "Fuses rainfall & 6h precipitation forecasts with severity scoring and vulnerability analysis.",
    tech: ["Google Gemini", "Structured JSON"],
    accent: "border-blue-200 bg-blue-50/50",
  },
  {
    title: "Resource Allocation & Logistics Planning",
    description:
      "Priority-ranked depot stock matching with zero over-allocation guards and vehicle assignment.",
    tech: ["Deterministic Engine", "FastAPI"],
    accent: "border-emerald-200 bg-emerald-50/50",
  },
  {
    title: "OR-Tools Route Optimisation",
    description:
      "Computes capacity-constrained delivery routes and dynamically recalculates detours around road closures.",
    tech: ["Google OR-Tools", "Google Maps Platform"],
    accent: "border-amber-200 bg-amber-50/50",
  },
  {
    title: "Human Approval & Dispatch",
    description:
      "Mandatory Human-in-the-Loop safety gate before committing inventory and tracking live convoy resolution.",
    tech: ["Firebase Auth", "React & TypeScript"],
    accent: "border-emerald-200 bg-emerald-50/50",
  },
];

export const ArchitectureView: React.FC<ArchitectureViewProps> = ({ serviceHealth }) => {
  const techStack = [
    { name: "Google Gemini", role: "Structured JSON Disaster Reasoning", key: "gemini" },
    { name: "Google Maps Platform", role: "Interactive Mapping & Distances", key: "google_maps" },
    { name: "Firebase", role: "Operator Auth & Firestore Sync", key: "firebase" },
    { name: "Google OR-Tools", role: "Capacitated Vehicle Routing", key: "ortools" },
  ];

  return (
    <div className="grid gap-4 lg:grid-cols-12">
      <section className="cmd-panel p-4 lg:col-span-8" aria-label="ResQSwarm System Architecture">
        <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#172033]">
              ResQSwarm Multi-Agent Pipeline
            </h2>
          </div>
          <span className="font-mono text-[11px] text-[#64748B]">PSO2 Architecture</span>
        </div>

        <div className="space-y-1.5">
          {ARCHITECTURE_STEPS.map((step, idx) => (
            <React.Fragment key={step.title}>
              <div className={`rounded-md border p-3 ${step.accent}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] font-semibold text-[#64748B]">
                      0{idx + 1}
                    </span>
                    <h3 className="text-xs font-semibold text-[#172033]">{step.title}</h3>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {step.tech.map((t) => (
                      <span
                        key={t}
                        className="rounded border border-[#E5E7EB] bg-white px-2 py-0.5 font-mono text-[10px] text-[#172033]"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                </div>
                <p className="mt-1 text-xs text-[#64748B]">{step.description}</p>
              </div>
              {idx < ARCHITECTURE_STEPS.length - 1 && (
                <div className="flex justify-center text-[#64748B]">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </section>

      <aside className="cmd-panel space-y-3 p-4 lg:col-span-4" aria-label="Technology Stack">
        <div className="flex items-center gap-2 border-b border-[#E5E7EB] pb-2.5">
          <Cpu className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-[#172033]">Core Technologies</h3>
        </div>

        <div className="space-y-2.5">
          {techStack.map((item) => (
            <div key={item.name} className="cmd-subpanel p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[#172033]">{item.name}</span>
                <span className="rounded border border-[#E5E7EB] bg-white px-2 py-0.5 font-mono text-[10px] text-[#2563EB]">
                  {serviceHealth[item.key] || "active"}
                </span>
              </div>
              <p className="mt-1 text-[11px] text-[#64748B]">{item.role}</p>
            </div>
          ))}
        </div>
      </aside>
    </div>
  );
};
