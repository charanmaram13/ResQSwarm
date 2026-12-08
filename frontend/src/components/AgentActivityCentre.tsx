import React from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Navigation,
  Package,
  Radio,
  Search,
  Truck,
} from "lucide-react";
import type {
  AgentActivityEvent,
  AgentName,
  AgentStatus,
  AgentSummary,
} from "../types/resqswarm";

interface AgentActivityCentreProps {
  agentSummaries: AgentSummary[];
  activities: AgentActivityEvent[];
}

const AGENT_ICON: Partial<Record<AgentName, React.ComponentType<{ className?: string }>>> = {
  disaster_detection: Radio,
  disaster_intelligence: Search,
  resource_management: Package,
  fleet_management: Truck,
  route_optimization: Navigation,
  relief_coordination: ClipboardCheck,
};

const STATUS_BADGE: Record<AgentStatus, string> = {
  idle: "border-[#E5E7EB] bg-[#F8FAFC] text-[#64748B]",
  working: "border-blue-200 bg-blue-50 text-[#2563EB]",
  completed: "border-emerald-200 bg-emerald-50 text-emerald-700",
  warning: "border-amber-200 bg-amber-50 text-amber-700",
  error: "border-red-200 bg-red-50 text-red-700",
};

export const AgentActivityCentre: React.FC<AgentActivityCentreProps> = ({
  agentSummaries,
  activities,
}) => {
  const recentFeed = [...activities].reverse().slice(0, 30);

  return (
    <div className="space-y-4">
      {/* 6 Autonomous Swarm Agents */}
      <section className="cmd-panel p-4" aria-label="Autonomous Swarm Agents">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#172033]">
              Autonomous Swarm Agents (6 Core Agents)
            </h2>
          </div>
          <span className="text-xs text-[#64748B]">
            Live operational state &amp; structured JSON handoffs
          </span>
        </div>

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {agentSummaries.map((agent) => {
            const Icon = AGENT_ICON[agent.agent_key] || Bot;
            return (
              <article key={agent.agent_key} className="cmd-subpanel flex flex-col justify-between p-3.5">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded border border-[#E5E7EB] bg-white p-1.5 text-[#2563EB]">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <h3 className="text-xs font-semibold text-[#172033]">{agent.name}</h3>
                        <p className="text-[11px] text-[#64748B]">{agent.role}</p>
                      </div>
                    </div>
                    <span
                      className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${STATUS_BADGE[agent.status] || STATUS_BADGE.idle}`}
                    >
                      {agent.status}
                    </span>
                  </div>

                  <div className="mt-3 space-y-1.5 text-xs">
                    <div>
                      <span className="font-medium text-[#64748B]">Assigned Task: </span>
                      <span className="text-[#172033]">{agent.assigned_task}</span>
                    </div>
                    <div>
                      <span className="font-medium text-[#64748B]">Latest Decision: </span>
                      <span className="text-[#172033]">{agent.latest_decision}</span>
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-[#E5E7EB] pt-2 text-[11px] text-[#64748B]">
                  <span>
                    Resources Handled:{" "}
                    <strong className="font-mono text-[#172033]">
                      {agent.resources_handled.toLocaleString()}
                    </strong>
                  </span>
                  <span>
                    Completed Ops:{" "}
                    <strong className="font-mono text-[#172033]">
                      {agent.completed_operations}
                    </strong>
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Real-Time Agent Execution Log */}
      <section className="cmd-panel p-4" aria-label="Agent Execution Log">
        <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <h3 className="text-sm font-semibold text-[#172033]">
            Structured Agent Execution Log ({activities.length})
          </h3>
          <span className="text-xs text-[#64748B]">Latest events first</span>
        </div>

        {recentFeed.length === 0 ? (
          <div className="rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-8 text-center text-xs text-[#64748B]">
            No agent execution logs yet. Trigger a scenario in the Simulation Centre or create an incident.
          </div>
        ) : (
          <div className="max-h-[460px] space-y-2.5 overflow-y-auto pr-1">
            {recentFeed.map((ev) => (
              <article key={ev.id} className="cmd-subpanel p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {ev.status === "completed" ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : ev.status === "warning" ? (
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                    ) : (
                      <Activity className="h-4 w-4 text-[#2563EB]" />
                    )}
                    <span className="text-xs font-semibold text-[#172033]">{ev.display_name}</span>
                    {ev.operation_id && (
                      <span className="rounded border border-[#E5E7EB] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#64748B]">
                        {ev.operation_id}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`rounded border px-2 py-0.5 font-mono text-[10px] uppercase ${STATUS_BADGE[ev.status] || STATUS_BADGE.idle}`}>
                      {ev.status}
                    </span>
                    <span className="font-mono text-[10px] text-[#64748B]">
                      {new Date(ev.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                </div>

                <p className="mt-1.5 text-xs font-medium text-[#172033]">{ev.task}</p>
                {ev.reasoning && <p className="mt-0.5 text-xs text-[#64748B]">{ev.reasoning}</p>}

                {ev.decisions_made.length > 0 && (
                  <ul className="mt-2 space-y-1 border-t border-[#E5E7EB] pt-2">
                    {ev.decisions_made.map((dec, idx) => (
                      <li key={idx} className="flex items-start gap-1.5 text-[11px] text-[#172033]">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#2563EB]" />
                        <span>{dec}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
