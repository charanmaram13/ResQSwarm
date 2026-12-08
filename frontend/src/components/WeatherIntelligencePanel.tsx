import React from "react";
import { CloudRain, Droplets, Thermometer, TrendingUp, Wind } from "lucide-react";
import type { WeatherIntelligenceOutput, WeatherRiskLevel } from "../types/resqswarm";

interface WeatherIntelligencePanelProps {
  weather: WeatherIntelligenceOutput | null;
}

const RISK_STYLE: Record<WeatherRiskLevel, string> = {
  extreme: "border-red-200 bg-red-50 text-red-700",
  high: "border-amber-200 bg-amber-50 text-amber-700",
  moderate: "border-blue-200 bg-blue-50 text-[#2563EB]",
  low: "border-emerald-200 bg-emerald-50 text-emerald-700",
};

const SOURCE_STYLE: Record<string, { label: string; cls: string }> = {
  live: { label: "LIVE API", cls: "border-emerald-200 bg-emerald-50 text-emerald-700" },
  cached: { label: "CACHED API", cls: "border-blue-200 bg-blue-50 text-[#2563EB]" },
  simulated: { label: "SIMULATED WEATHER", cls: "border-amber-200 bg-amber-50 text-amber-700" },
};

export const WeatherIntelligencePanel: React.FC<WeatherIntelligencePanelProps> = ({ weather }) => {
  const sourceBadge =
    (weather && SOURCE_STYLE[weather.data_source]) || SOURCE_STYLE.simulated;

  return (
    <section className="cmd-panel p-4" aria-label="Weather Conditions and Risk">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] pb-2.5">
        <div className="flex items-center gap-2">
          <CloudRain className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">Weather &amp; Flood Risk Assessment</h2>
        </div>
        <span className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${sourceBadge.cls}`}>
          {sourceBadge.label}
        </span>
      </div>

      {!weather || weather.assessments.length === 0 ? (
        <div className="rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-4 text-xs text-[#64748B]">
          Weather Intelligence stands ready. Trigger a scenario in Simulation Centre or create an incident to assess rainfall, temperature &amp; 6h forecasts.
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-3">
          {weather.assessments.map((w) => (
            <div key={w.location_id} className="cmd-subpanel flex flex-col justify-between p-3">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-xs font-semibold text-[#172033]">{w.location_name}</h3>
                  <span
                    className={`shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${RISK_STYLE[w.risk_level] || RISK_STYLE.moderate}`}
                  >
                    {w.risk_level}
                  </span>
                </div>

                <div className="mt-2 grid grid-cols-2 gap-1.5 text-[11px] text-[#172033]">
                  <div className="flex items-center gap-1.5">
                    <Droplets className="h-3.5 w-3.5 text-[#2563EB]" />
                    <span className="font-mono">{w.rainfall_mm_hr} mm/hr</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Thermometer className="h-3.5 w-3.5 text-amber-600" />
                    <span className="font-mono">{w.temperature_c}°C</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <CloudRain className="h-3.5 w-3.5 text-[#64748B]" />
                    <span className="font-mono">6h: {w.forecast_6h_rainfall_mm} mm</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Wind className="h-3.5 w-3.5 text-[#64748B]" />
                    <span className="font-mono">{w.wind_kmh} km/h</span>
                  </div>
                </div>
              </div>

              <div className="mt-2 border-t border-[#E5E7EB] pt-2 text-[11px] text-[#64748B]">
                <span className="inline-flex items-center gap-1 font-semibold text-[#172033]">
                  <TrendingUp className="h-3 w-3 text-amber-600" /> {w.risk_trend}:
                </span>{" "}
                {w.risk_reason}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
};
