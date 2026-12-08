import React, { useState } from "react";
import { CheckCircle2, RotateCcw, Settings, Shield } from "lucide-react";
import type { SafeSettingsView } from "../types/resqswarm";

interface SettingsPanelProps {
  settings: SafeSettingsView | null;
  onToggleDemoMode: (nextValue: boolean) => Promise<void>;
  onResetSystem: () => Promise<void>;
}

export const SettingsPanel: React.FC<SettingsPanelProps> = ({
  settings,
  onToggleDemoMode,
  onResetSystem,
}) => {
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const adapters = [
    { name: "Google Gemini AI", configured: settings?.gemini_configured, fallback: "Deterministic JSON Reasoning" },
    { name: "Google Maps Platform", configured: settings?.google_maps_configured, fallback: "Vector Operations Map & Graph Distances" },
    { name: "Firebase Auth & Firestore", configured: settings?.firebase_configured, fallback: "Local Operator Session & State Mirror" },
    { name: "Weather Intelligence API", configured: settings?.weather_configured, fallback: "Deterministic Simulated Weather Profiles" },
    { name: "Google OR-Tools Solver", configured: settings?.ortools_active ?? true, fallback: "Built-in VRP Engine" },
  ];

  return (
    <div className="grid gap-4 lg:grid-cols-12">
      <section className="cmd-panel space-y-4 p-4 lg:col-span-7" aria-label="Service Adapter Status">
        <div className="flex items-center gap-2 border-b border-[#E5E7EB] pb-2.5">
          <Settings className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">
            External Integrations &amp; Security Posture
          </h2>
        </div>

        <div className="space-y-2.5">
          {adapters.map((item) => (
            <div key={item.name} className="cmd-subpanel flex items-center justify-between p-3 text-xs">
              <div>
                <div className="font-semibold text-[#172033]">{item.name}</div>
                <div className="text-[11px] text-[#64748B]">
                  {item.configured ? "Configured via environment variables" : `Fallback active: ${item.fallback}`}
                </div>
              </div>
              <span
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                  item.configured
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-[#E5E7EB] bg-white text-[#64748B]"
                }`}
              >
                <CheckCircle2 className="h-3 w-3" />
                {item.configured ? "Live Ready" : "Mock Adapter"}
              </span>
            </div>
          ))}
        </div>

        <div className="flex items-start gap-2 rounded-md border border-blue-200 bg-blue-50 p-3 text-xs text-[#172033]">
          <Shield className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" />
          <span>
            API keys are stored strictly in backend environment variables (<code>backend/.env</code>) and are never returned to or committed in the frontend bundle.
          </span>
        </div>
      </section>

      <section className="cmd-panel space-y-4 p-4 lg:col-span-5" aria-label="Operational Preferences">
        <h3 className="border-b border-[#E5E7EB] pb-2.5 text-sm font-semibold text-[#172033]">
          Operational Controls
        </h3>

        {error && (
          <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <div className="cmd-subpanel flex items-center justify-between p-3 text-xs">
          <div>
            <div className="font-semibold text-[#172033]">Simulation / Demo Mode</div>
            <div className="text-[11px] text-[#64748B]">
              Uses deterministic local adapters when external keys are omitted
            </div>
          </div>
          <button
            type="button"
            disabled={saving || resetting || !settings}
            onClick={async () => {
              if (!settings) return;
              setError(null);
              setSaving(true);
              try {
                await onToggleDemoMode(!settings.demo_mode);
              } catch (err) {
                setError(err instanceof Error ? err.message : "Failed to update settings");
              } finally {
                setSaving(false);
              }
            }}
            className={`rounded-md border px-3 py-1.5 font-mono text-xs font-semibold ${
              settings?.demo_mode
                ? "border-blue-200 bg-blue-50 text-[#2563EB]"
                : "border-[#E5E7EB] bg-white text-[#64748B]"
            }`}
          >
            {settings?.demo_mode ? "ENABLED" : "DISABLED"}
          </button>
        </div>

        <div className="cmd-subpanel flex items-center justify-between p-3 text-xs">
          <div>
            <div className="font-semibold text-[#172033]">Auth Requirement</div>
            <div className="text-[11px] text-[#64748B]">Controlled via REQUIRE_AUTH env var</div>
          </div>
          <span className="font-mono text-xs text-[#64748B]">
            {settings?.require_auth ? "ENFORCED" : "DEMO BYPASS"}
          </span>
        </div>

        <button
          type="button"
          disabled={saving || resetting}
          onClick={async () => {
            setError(null);
            setResetting(true);
            try {
              await onResetSystem();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Failed to reset operational state");
            } finally {
              setResetting(false);
            }
          }}
          className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-[#E5E7EB] bg-white px-4 py-2 text-xs font-semibold text-[#172033] hover:bg-[#F8FAFC] disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5 text-[#64748B]" />
          <span>{resetting ? "Resetting..." : "Reset All Operational State"}</span>
        </button>
      </section>
    </div>
  );
};
