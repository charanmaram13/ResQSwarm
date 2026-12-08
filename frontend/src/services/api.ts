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

const DEFAULT_TIMEOUT_MS = 25000;

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
  timeoutMs: number = DEFAULT_TIMEOUT_MS
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const controller = new AbortController();
  const externalSignal = options.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }
  const timerId = window.setTimeout(() => controller.abort(), timeoutMs);

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("Request timed out or was cancelled");
    }
    throw err;
  } finally {
    window.clearTimeout(timerId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    const text = await res.text().catch(() => "");
    if (text) {
      try {
        const errBody = JSON.parse(text) as {
          detail?: unknown;
          message?: unknown;
          error?: unknown;
        };
        const candidate = errBody?.detail ?? errBody?.message ?? errBody?.error;
        if (candidate) {
          detail = typeof candidate === "string" ? candidate : JSON.stringify(candidate);
        }
      } catch {
        const trimmed = text.trim();
        if (trimmed && !trimmed.startsWith("<")) {
          detail = trimmed.slice(0, 200);
        }
      }
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  const bodyText = await res.text();
  if (!bodyText.trim()) {
    return undefined as T;
  }
  return JSON.parse(bodyText) as T;
}

export const api = {
  getState: (signal?: AbortSignal) => request<OperationalStateSnapshot>("/api/state", { signal }),

  getHealth: () =>
    request<{
      status: string;
      demo_mode: boolean;
      services: Record<string, string>;
    }>("/api/health"),

  submitReport: (payload: EmergencyReportCreate, token?: string | null) =>
    request<{ report: unknown; operation: ReliefPlan | null }>(
      "/api/reports?auto_orchestrate=true",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    ),

  startFloodSimulation: (token?: string | null) =>
    request<SimulationStatus>(
      "/api/simulation/flood/start",
      {
        method: "POST",
      },
      token
    ),

  resetSimulation: (token?: string | null) =>
    request<{ status: string }>(
      "/api/simulation/reset",
      {
        method: "POST",
      },
      token
    ),

  simulateRoadBlockage: (
    payload: {
      name: string;
      from_node: string;
      to_node: string;
      coordinates: Coordinates;
      reason: string;
      operation_id?: string;
    },
    token?: string | null
  ) => {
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
      },
      token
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

  startHackathonDemo: (autoAdvance = true, token?: string | null) =>
    request<DemoPresentationStatus>(
      `/api/demo/start?auto_advance=${autoAdvance ? "true" : "false"}&step_delay=2.4`,
      { method: "POST" },
      token
    ),

  pauseDemo: (token?: string | null) =>
    request<DemoPresentationStatus>("/api/demo/pause", { method: "POST" }, token),

  resumeDemo: (token?: string | null) =>
    request<DemoPresentationStatus>("/api/demo/resume", { method: "POST" }, token),

  nextDemoStage: (token?: string | null) =>
    request<DemoPresentationStatus>("/api/demo/next", { method: "POST" }, token),

  prevDemoStage: (token?: string | null) =>
    request<DemoPresentationStatus>("/api/demo/prev", { method: "POST" }, token),

  resetDemo: (token?: string | null) =>
    request<DemoPresentationStatus>("/api/demo/reset", { method: "POST" }, token),

  triggerWhatIfFlood: (token?: string | null) =>
    request<WhatIfResult>("/api/demo/what-if", { method: "POST" }, token),

  startCustomSimulation: (payload: CustomSimulationRequest, token?: string | null) =>
    request<ReliefPlan>(
      "/api/simulation/custom/start",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    ),

  getSettings: (signal?: AbortSignal) => request<SafeSettingsView>("/api/settings", { signal }),

  updateSettings: (payload: { demo_mode?: boolean }, token?: string | null) =>
    request<SafeSettingsView>(
      "/api/settings",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    ),
};
