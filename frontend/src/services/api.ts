import type {
  Coordinates,
  CustomSimulationRequest,
  DemoPresentationStatus,
  EmergencyReportCreate,
  OperationalStateSnapshot,
  ReliefPlan,
  SafeSettingsView,
  SimulationStatus,
  WhatIfResult,
} from "../types/resqswarm";

const DEFAULT_PROD_API_URL = "https://resqswarm.onrender.com";
const RAW_API_BASE =
  import.meta.env.VITE_API_BASE_URL?.trim() ||
  (import.meta.env.PROD ? DEFAULT_PROD_API_URL : "");
const API_BASE = RAW_API_BASE.replace(/\/+$/, "");

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // keep generic message
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getState: () => request<OperationalStateSnapshot>("/api/state"),

  getHealth: () =>
    request<{
      status: string;
      demo_mode: boolean;
      services: Record<string, string>;
    }>("/api/health"),

  submitReport: (payload: EmergencyReportCreate) =>
    request<{ report: unknown; operation: ReliefPlan | null }>(
      "/api/reports?auto_orchestrate=true",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  startFloodSimulation: () =>
    request<SimulationStatus>("/api/simulation/flood/start", {
      method: "POST",
    }),

  resetSimulation: () =>
    request<{ status: string }>("/api/simulation/reset", {
      method: "POST",
    }),

  simulateRoadBlockage: (payload: {
    name: string;
    from_node: string;
    to_node: string;
    coordinates: Coordinates;
    reason: string;
    operation_id?: string;
  }) => {
    const query = payload.operation_id
      ? `?operation_id=${encodeURIComponent(payload.operation_id)}`
      : "";
    return request<{ blockage: unknown; updated_operation: ReliefPlan | null }>(
      `/api/blockages${query}`,
      {
        method: "POST",
        body: JSON.stringify({
          name: payload.name,
          from_node: payload.from_node,
          to_node: payload.to_node,
          coordinates: payload.coordinates,
          reason: payload.reason,
        }),
      }
    );
  },

  approveOperation: (
    operationId: string,
    operatorName: string,
    notes: string,
    token?: string | null
  ) =>
    request<ReliefPlan>(
      `/api/operations/${encodeURIComponent(operationId)}/approve?simulate_delivery=true`,
      {
        method: "POST",
        body: JSON.stringify({ operator_name: operatorName, notes }),
      },
      token
    ),

  rejectOperation: (
    operationId: string,
    operatorName: string,
    notes: string,
    token?: string | null
  ) =>
    request<ReliefPlan>(
      `/api/operations/${encodeURIComponent(operationId)}/reject`,
      {
        method: "POST",
        body: JSON.stringify({ operator_name: operatorName, notes }),
      },
      token
    ),

  startHackathonDemo: (autoAdvance = true) =>
    request<DemoPresentationStatus>(
      `/api/demo/start?auto_advance=${autoAdvance ? "true" : "false"}&step_delay=2.4`,
      { method: "POST" }
    ),

  pauseDemo: () =>
    request<DemoPresentationStatus>("/api/demo/pause", { method: "POST" }),

  resumeDemo: () =>
    request<DemoPresentationStatus>("/api/demo/resume", { method: "POST" }),

  nextDemoStage: () =>
    request<DemoPresentationStatus>("/api/demo/next", { method: "POST" }),

  prevDemoStage: () =>
    request<DemoPresentationStatus>("/api/demo/prev", { method: "POST" }),

  resetDemo: () =>
    request<DemoPresentationStatus>("/api/demo/reset", { method: "POST" }),

  triggerWhatIfFlood: () =>
    request<WhatIfResult>("/api/demo/what-if", { method: "POST" }),

  startCustomSimulation: (payload: CustomSimulationRequest) =>
    request<ReliefPlan>("/api/simulation/custom/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getSettings: () => request<SafeSettingsView>("/api/settings"),

  updateSettings: (payload: { demo_mode?: boolean }) =>
    request<SafeSettingsView>("/api/settings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
