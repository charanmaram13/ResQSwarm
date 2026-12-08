import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Bell, Bot, Package, ShieldCheck } from "lucide-react";
import { AgentActivityCentre } from "./components/AgentActivityCentre";
import { AnalyticsPanel } from "./components/AnalyticsPanel";
import { AuthModal } from "./components/AuthModal";
import { CommandKPIs } from "./components/CommandKPIs";
import { DecisionExplanationPanel } from "./components/DecisionExplanationPanel";
import { DisasterMap } from "./components/DisasterMap";
import { EmergencyReportsPanel } from "./components/EmergencyReportsPanel";
import { FinalImpactDashboard } from "./components/FinalImpactDashboard";
import { FleetRoutePanel } from "./components/FleetRoutePanel";
import { ResourceAllocationCentre } from "./components/ResourceAllocationCentre";
import { SettingsPanel } from "./components/SettingsPanel";
import { Sidebar, type NavSectionId } from "./components/Sidebar";
import { SimulationCentre } from "./components/SimulationCentre";
import { TopBar } from "./components/TopBar";
import { WeatherIntelligencePanel } from "./components/WeatherIntelligencePanel";
import { WhatIfComparisonBanner } from "./components/WhatIfComparisonBanner";
import { useSwarmSocket } from "./hooks/useSwarmSocket";
import { api } from "./services/api";
import {
  signInOperator,
  signOutOperator,
  subscribeAuth,
  type OperatorSession,
} from "./services/firebase";
import type {
  AgentActivityEvent,
  CustomSimulationRequest,
  DemoPresentationStatus,
  EmergencyReportCreate,
  MonitoringAlert,
  OperationalStateSnapshot,
  SafeSettingsView,
  SimulationStatus,
  SimulationTimelineStep,
  WeatherIntelligenceOutput,
  WhatIfResult,
} from "./types/resqswarm";

export function App() {
  const [state, setState] = useState<OperationalStateSnapshot | null>(null);
  const [settingsView, setSettingsView] = useState<SafeSettingsView | null>(null);
  const [activeSection, setActiveSection] = useState<NavSectionId>("overview");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [session, setSession] = useState<OperatorSession | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  const loadSeqRef = useRef(0);
  const loadAbortRef = useRef<AbortController | null>(null);

  const loadState = useCallback(async () => {
    const reqId = ++loadSeqRef.current;
    loadAbortRef.current?.abort();
    const controller = new AbortController();
    loadAbortRef.current = controller;
    try {
      const [snapshot, safeSettings] = await Promise.all([
        api.getState(controller.signal),
        api.getSettings(controller.signal).catch(() => null),
      ]);
      if (reqId !== loadSeqRef.current) return;
      setState(snapshot);
      if (safeSettings) {
        setSettingsView(safeSettings);
      }
      setBannerError(null);
    } catch (err) {
      if (reqId !== loadSeqRef.current) return;
      if (controller.signal.aborted) return;
      setBannerError(
        err instanceof Error
          ? `Backend connection error: ${err.message}`
          : "Unable to reach ResQSwarm backend"
      );
    } finally {
      if (reqId === loadSeqRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadState();
    const unsub = subscribeAuth((sess) => setSession(sess));
    return () => {
      loadAbortRef.current?.abort();
      unsub();
    };
  }, [loadState]);

  const handleWsEvent = useCallback(
    (type: string, payload: unknown) => {
      if (typeof payload !== "object" || payload === null) {
        if (type === "state_update") loadState();
        return;
      }
      if (type === "agent_activity") {
        const event = payload as AgentActivityEvent;
        if (typeof event.id !== "string") return;
        setState((prev) => {
          if (!prev) return prev;
          const exists = prev.agent_activities.some((a) => a.id === event.id);
          if (exists) return prev;
          return {
            ...prev,
            agent_activities: [...prev.agent_activities.slice(-149), event],
          };
        });
      } else if (type === "simulation_progress") {
        const sim = payload as SimulationStatus;
        if (typeof sim.phase !== "string") return;
        setState((prev) => (prev ? { ...prev, simulation: sim } : prev));
        if (sim.phase === "awaiting_human_approval" || sim.phase === "completed") {
          loadState();
        }
      } else if (type === "simulation_timeline") {
        const data = payload as { timeline?: SimulationTimelineStep[] };
        if (Array.isArray(data.timeline)) {
          setState((prev) =>
            prev ? { ...prev, simulation_timeline: data.timeline! } : prev
          );
        }
      } else if (type === "demo_status") {
        const demo = payload as DemoPresentationStatus;
        if (typeof demo.current_stage !== "number") return;
        setState((prev) => (prev ? { ...prev, demo } : prev));
        loadState();
      } else if (type === "weather_update") {
        const weather = payload as WeatherIntelligenceOutput;
        if (!Array.isArray(weather.assessments)) return;
        setState((prev) => (prev ? { ...prev, weather } : prev));
      } else if (type === "what_if_update") {
        const whatIf = payload as WhatIfResult;
        if (typeof whatIf.summary !== "string") return;
        setState((prev) => (prev ? { ...prev, what_if: whatIf } : prev));
      } else if (type === "alert") {
        const alert = payload as MonitoringAlert;
        if (typeof alert.id !== "string") return;
        setState((prev) =>
          prev ? { ...prev, alerts: [alert, ...prev.alerts].slice(0, 30) } : prev
        );
      } else if (type === "state_update") {
        loadState();
      }
    },
    [loadState]
  );

  const { connected: wsConnected } = useSwarmSocket({
    onEvent: handleWsEvent,
    token: session?.token,
  });

  const activeOperation = useMemo(() => {
    if (!state || state.operations.length === 0) return null;
    return state.operations[state.operations.length - 1];
  }, [state]);

  const pendingApprovals = useMemo(() => {
    if (!state) return [];
    return state.operations.filter((op) => op.status === "awaiting_approval");
  }, [state]);

  const completedDeliveriesCount = useMemo(() => {
    if (!state) return 0;
    const activeDone = state.operations.reduce(
      (sum, op) =>
        sum +
        op.delivery_schedule.filter(
          (d) => d.status === "delivered" || d.progress_pct >= 100
        ).length,
      0
    );
    const historicalLocations = state.analytics.reduce(
      (sum, a) => sum + a.locations_count,
      0
    );
    return activeDone + historicalLocations;
  }, [state]);

  const handleSubmitReport = async (payload: EmergencyReportCreate) => {
    await api.submitReport(payload, session?.token);
    await loadState();
    setActiveSection("logistics");
  };

  const handleSimulateBlockage = async () => {
    setBannerError(null);
    const targetReport = state?.reports[0];
    const targetWh = state?.warehouses[0];
    try {
      await api.simulateRoadBlockage(
        {
          name: targetReport
            ? `Corridor to ${targetReport.location_name.split(" ")[0]} (Blocked Artery)`
            : "Primary Relief Arterial (Blocked)",
          from_node: targetWh?.id || "wh-central",
          to_node: targetReport?.id || "zone-1",
          coordinates: targetReport
            ? {
                lat: Number(
                  ((targetReport.coordinates.lat + (targetWh?.coordinates.lat || 13.0)) / 2).toFixed(5)
                ),
                lng: Number(
                  ((targetReport.coordinates.lng + (targetWh?.coordinates.lng || 80.2)) / 2).toFixed(5)
                ),
              }
            : { lat: 12.9942, lng: 80.2194 },
          reason: "Simulated corridor obstruction & waterlogging",
          operation_id: activeOperation?.operation_id,
        },
        session?.token
      );
      await loadState();
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to simulate blockage");
    }
  };

  const handleApprove = async (operationId: string, notes: string) => {
    await api.approveOperation(
      operationId,
      session?.displayName || "Operations Supervisor",
      notes,
      session?.token
    );
    await loadState();
    setActiveSection("logistics");
  };

  const handleReject = async (operationId: string, notes: string) => {
    await api.rejectOperation(
      operationId,
      session?.displayName || "Operations Supervisor",
      notes,
      session?.token
    );
    await loadState();
  };

  const handleRunCustomSimulation = async (payload: CustomSimulationRequest) => {
    try {
      await api.startCustomSimulation(payload, session?.token);
      await loadState();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to run custom simulation";
      setBannerError(msg);
      throw err;
    }
  };

  const handleStartMultiZoneDemo = async () => {
    try {
      await api.startHackathonDemo(true, session?.token);
      await loadState();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to start multi-zone demo";
      setBannerError(msg);
      throw err;
    }
  };

  const handleTriggerWhatIf = async () => {
    try {
      await api.triggerWhatIfFlood(session?.token);
      await loadState();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to trigger What-If flood escalation";
      setBannerError(msg);
      throw err;
    }
  };

  const handleReset = async () => {
    try {
      await api.resetDemo(session?.token);
      await loadState();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to reset operational state";
      setBannerError(msg);
      throw err;
    }
  };

  if (loading && !state) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-[#172033]">
        <div className="text-center">
          <div className="mx-auto mb-3 h-7 w-7 animate-spin rounded-full border-2 border-[#2563EB] border-t-transparent" />
          <p className="text-sm font-medium">Loading ResQSwarm Operations Console...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#F8FAFC] text-[#172033]">
      {state && (
        <TopBar
          wsConnected={wsConnected}
          demoMode={state.summary.demo_mode}
          alerts={state.alerts}
          session={session}
          onToggleMobileNav={() => setMobileNavOpen((v) => !v)}
          onOpenAuthModal={() => setAuthModalOpen(true)}
          onSignOut={async () => {
            try {
              await signOutOperator();
              setSession(null);
            } catch (err) {
              setBannerError(err instanceof Error ? err.message : "Failed to sign out");
            }
          }}
        />
      )}

      <div className="flex flex-1">
        <Sidebar
          activeSection={activeSection}
          onSelectSection={setActiveSection}
          mobileOpen={mobileNavOpen}
          onCloseMobile={() => setMobileNavOpen(false)}
          badges={{
            incidents: state?.reports.length,
            pendingApproval: pendingApprovals.length,
          }}
        />

        <main className="min-w-0 flex-1 space-y-4 p-4 sm:p-6">
          {bannerError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700"
            >
              <span>{bannerError}</span>
              {!state && (
                <button
                  type="button"
                  onClick={() => {
                    setLoading(true);
                    void loadState();
                  }}
                  className="rounded border border-red-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-100"
                >
                  Retry Connection
                </button>
              )}
            </div>
          )}

          {/* Pending Dispatch Approval Banner */}
          {pendingApprovals.length > 0 && activeSection !== "logistics" && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5">
              <div className="flex items-center gap-2 text-xs text-amber-900">
                <ShieldCheck className="h-4 w-4 text-amber-600" />
                <span>
                  <strong>{pendingApprovals.length} relief plan(s)</strong> staged and awaiting
                  supervisor authorization before dispatch.
                </span>
              </div>
              <button
                type="button"
                onClick={() => setActiveSection("logistics")}
                className="rounded-md bg-[#2563EB] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Review &amp; Dispatch
              </button>
            </div>
          )}

          {/* Section Content */}
          {state && activeSection === "overview" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h1 className="text-lg font-semibold text-[#172033]">
                    Emergency Operations Overview
                  </h1>
                  <p className="text-xs text-[#64748B]">
                    Real-time swarm coordination, supply allocation, and route status
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveSection("simulation")}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                >
                  <span>Open Simulation Centre</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>

              <CommandKPIs
                summary={state.summary}
                reports={state.reports}
                completedDeliveriesCount={completedDeliveriesCount}
              />

              {state.what_if && (
                <WhatIfComparisonBanner
                  whatIf={state.what_if}
                  onReviewUpdatedPlan={() => setActiveSection("logistics")}
                />
              )}

              {/* Map + Incident & Agent Activity Summary */}
              <div className="grid gap-4 xl:grid-cols-12">
                <div className="xl:col-span-7">
                  <DisasterMap
                    reports={state.reports}
                    warehouses={state.warehouses}
                    hospitals={state.hospitals}
                    shelters={state.shelters}
                    vehicles={state.vehicles}
                    blockages={state.road_blockages}
                    weatherAssessments={state.weather?.assessments || []}
                    activeOperation={activeOperation}
                    compact
                    onSimulateBlockage={handleSimulateBlockage}
                  />
                </div>

                <div className="space-y-4 xl:col-span-5">
                  {/* Live Incident Activity */}
                  <section className="cmd-panel p-4" aria-label="Live Incident Activity">
                    <div className="mb-2.5 flex items-center justify-between border-b border-[#E5E7EB] pb-2">
                      <h2 className="text-sm font-semibold text-[#172033]">
                        Live Incident Activity
                      </h2>
                      <button
                        type="button"
                        onClick={() => setActiveSection("incidents")}
                        className="text-xs font-medium text-[#2563EB] hover:underline"
                      >
                        Manage &rarr;
                      </button>
                    </div>
                    {state.reports.length === 0 ? (
                      <p className="text-xs text-[#64748B]">
                        No active incidents. Launch a scenario in Simulation Centre or create an incident.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {state.reports.slice(0, 4).map((rep) => (
                          <div
                            key={rep.id}
                            className="cmd-subpanel flex items-center justify-between gap-2 px-3 py-2 text-xs"
                          >
                            <div className="min-w-0">
                              <div className="truncate font-semibold text-[#172033]">
                                {rep.location_name}
                              </div>
                              <div className="text-[11px] text-[#64748B]">
                                {rep.disaster_type} · {rep.affected_population.toLocaleString()} affected
                              </div>
                            </div>
                            <span
                              className={`shrink-0 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                                rep.severity === "critical"
                                  ? "border-red-200 bg-red-50 text-red-700"
                                  : "border-amber-200 bg-amber-50 text-amber-700"
                              }`}
                            >
                              {rep.severity || "high"}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </section>

                  {/* Agent Activity Summary */}
                  <section className="cmd-panel p-4" aria-label="Agent Activity Summary">
                    <div className="mb-2.5 flex items-center justify-between border-b border-[#E5E7EB] pb-2">
                      <div className="flex items-center gap-1.5">
                        <Bot className="h-4 w-4 text-[#2563EB]" />
                        <h2 className="text-sm font-semibold text-[#172033]">
                          Agent Activity Summary
                        </h2>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveSection("agents")}
                        className="text-xs font-medium text-[#2563EB] hover:underline"
                      >
                        View All 6 &rarr;
                      </button>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {state.agent_summaries.map((ag) => (
                        <div key={ag.agent_key} className="cmd-subpanel p-2 text-xs">
                          <div className="flex items-center justify-between gap-1">
                            <span className="truncate font-semibold text-[#172033]">
                              {ag.name.replace(" Agent", "")}
                            </span>
                            <span
                              className={`rounded px-1.5 py-0.5 font-mono text-[9px] uppercase ${
                                ag.status === "completed"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : ag.status === "working"
                                  ? "bg-blue-50 text-[#2563EB]"
                                  : "bg-slate-100 text-[#64748B]"
                              }`}
                            >
                              {ag.status}
                            </span>
                          </div>
                          <p className="mt-1 truncate text-[11px] text-[#64748B]">
                            {ag.assigned_task}
                          </p>
                        </div>
                      ))}
                    </div>
                  </section>
                </div>
              </div>

              {/* Resource Availability + Recent Alerts */}
              <div className="grid gap-4 lg:grid-cols-12">
                <section className="cmd-panel p-4 lg:col-span-7" aria-label="Resource Availability">
                  <div className="mb-2.5 flex items-center justify-between border-b border-[#E5E7EB] pb-2">
                    <div className="flex items-center gap-1.5">
                      <Package className="h-4 w-4 text-[#2563EB]" />
                      <h2 className="text-sm font-semibold text-[#172033]">
                        Resource Availability by Hub
                      </h2>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveSection("resources")}
                      className="text-xs font-medium text-[#2563EB] hover:underline"
                    >
                      Inventory &rarr;
                    </button>
                  </div>
                  <div className="grid gap-2.5 sm:grid-cols-3">
                    {state.warehouses.map((wh) => {
                      const totalStock = Object.values(wh.inventory).reduce((a, b) => a + b, 0);
                      return (
                        <div key={wh.id} className="cmd-subpanel p-3 text-xs">
                          <div className="font-semibold text-[#172033]">
                            {wh.name.split(" (")[0]}
                          </div>
                          <div className="mt-1 font-mono text-base font-semibold text-[#2563EB]">
                            {totalStock.toLocaleString()}
                          </div>
                          <div className="text-[11px] text-[#64748B]">
                            {wh.inventory.water_liters.toLocaleString()}L water ·{" "}
                            {wh.inventory.medical_kits} med kits
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </section>

                <section className="cmd-panel p-4 lg:col-span-5" aria-label="Recent Emergency Alerts">
                  <div className="mb-2.5 flex items-center justify-between border-b border-[#E5E7EB] pb-2">
                    <div className="flex items-center gap-1.5">
                      <Bell className="h-4 w-4 text-amber-600" />
                      <h2 className="text-sm font-semibold text-[#172033]">
                        Recent Emergency Alerts
                      </h2>
                    </div>
                    <span className="font-mono text-[11px] text-[#64748B]">
                      {state.alerts.length}
                    </span>
                  </div>
                  {state.alerts.length === 0 ? (
                    <p className="text-xs text-[#64748B]">No recent corridor or disruption alerts.</p>
                  ) : (
                    <div className="space-y-2">
                      {state.alerts.slice(0, 3).map((al) => (
                        <div
                          key={al.id}
                          className="rounded-md border border-red-200 bg-red-50 p-2.5 text-xs"
                        >
                          <div className="font-semibold text-red-800">{al.title}</div>
                          <p className="mt-0.5 text-[11px] text-red-700">{al.message}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              <WeatherIntelligencePanel weather={state.weather} />
              <DecisionExplanationPanel decisions={state.decision_explanations} showEmptyState />
              {state.impact.operation_id && <FinalImpactDashboard impact={state.impact} />}
            </div>
          )}

          {state && activeSection === "map" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Live Emergency Map</h1>
                <p className="text-xs text-[#64748B]">
                  Disaster zones, hospitals, relief warehouses, emergency shelters, vehicles, and OR-Tools routes
                </p>
              </div>
              <DisasterMap
                reports={state.reports}
                warehouses={state.warehouses}
                hospitals={state.hospitals}
                shelters={state.shelters}
                vehicles={state.vehicles}
                blockages={state.road_blockages}
                weatherAssessments={state.weather?.assessments || []}
                activeOperation={activeOperation}
                onSimulateBlockage={handleSimulateBlockage}
              />
            </div>
          )}

          {state && activeSection === "incidents" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Emergency Incidents</h1>
                <p className="text-xs text-[#64748B]">
                  Create emergency reports, assign severity, and track response progress
                </p>
              </div>
              <EmergencyReportsPanel
                reports={state.reports}
                onSubmitReport={handleSubmitReport}
              />
            </div>
          )}

          {state && activeSection === "agents" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Autonomous Swarm Agents</h1>
                <p className="text-xs text-[#64748B]">
                  Six specialized agents collaborating via structured JSON contracts
                </p>
              </div>
              <AgentActivityCentre
                agentSummaries={state.agent_summaries}
                activities={state.agent_activities}
              />
              <DecisionExplanationPanel decisions={state.decision_explanations} showEmptyState />
            </div>
          )}

          {state && activeSection === "resources" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Resource Inventory &amp; Allocation</h1>
                <p className="text-xs text-[#64748B]">
                  Food, drinking water, medical supplies, rescue equipment, and emergency vehicles
                </p>
              </div>
              <ResourceAllocationCentre
                warehouses={state.warehouses}
                vehicles={state.vehicles}
                activeOperation={activeOperation}
              />
            </div>
          )}

          {state && activeSection === "logistics" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Logistics &amp; Route Optimisation</h1>
                <p className="text-xs text-[#64748B]">
                  Multi-destination OR-Tools routing, capacity constraints, blockage handling, and dispatch approval
                </p>
              </div>
              <FleetRoutePanel
                vehicles={state.vehicles}
                blockages={state.road_blockages}
                operations={state.operations}
                activeOperation={activeOperation}
                operatorName={session?.displayName || "Operations Supervisor"}
                onSimulateBlockage={handleSimulateBlockage}
                onApprove={handleApprove}
                onReject={handleReject}
              />
            </div>
          )}

          {state && activeSection === "simulation" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Simulation Centre</h1>
                <p className="text-xs text-[#64748B]">
                  Select disaster, location, and severity to execute the complete autonomous swarm lifecycle
                </p>
              </div>
              <SimulationCentre
                state={state}
                onRunCustomSimulation={handleRunCustomSimulation}
                onStartMultiZoneFloodDemo={handleStartMultiZoneDemo}
                onTriggerWhatIf={handleTriggerWhatIf}
                onReset={handleReset}
              />
            </div>
          )}

          {state && activeSection === "analytics" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Reports &amp; Analytics</h1>
                <p className="text-xs text-[#64748B]">
                  Response time metrics, resource distribution charts, and completed operations
                </p>
              </div>
              {state.impact.operation_id && <FinalImpactDashboard impact={state.impact} />}
              <AnalyticsPanel analytics={state.analytics} operations={state.operations} />
            </div>
          )}

          {activeSection === "settings" && (
            <div className="space-y-4">
              <div>
                <h1 className="text-lg font-semibold text-[#172033]">Settings</h1>
                <p className="text-xs text-[#64748B]">
                  Adapter connectivity, environment security posture, and operational controls
                </p>
              </div>
              <SettingsPanel
                settings={settingsView}
                onToggleDemoMode={async (nextValue) => {
                  const updated = await api.updateSettings({ demo_mode: nextValue }, session?.token);
                  setSettingsView(updated);
                  await loadState();
                }}
                onResetSystem={handleReset}
              />
            </div>
          )}
        </main>
      </div>

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSignIn={async (email, password) => {
          const sess = await signInOperator(email, password);
          setSession(sess);
        }}
      />
    </div>
  );
}

export default App;
