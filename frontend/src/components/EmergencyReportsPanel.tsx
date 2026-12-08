import React, { useState } from "react";
import { FilePlus2, MapPin, Send, Users } from "lucide-react";
import type {
  DisasterType,
  EmergencyReport,
  EmergencyReportCreate,
  SeverityLevel,
} from "../types/resqswarm";

interface EmergencyReportsPanelProps {
  reports: EmergencyReport[];
  onSubmitReport: (payload: EmergencyReportCreate) => Promise<void>;
}

const PRESET_LOCATIONS = [
  { label: "Adyar Estuary Ward", lat: 13.0012, lng: 80.2565 },
  { label: "Velachery Low-Lying Basin", lat: 12.9815, lng: 80.218 },
  { label: "Mudichur Riverfront Settlement", lat: 12.912, lng: 80.068 },
  { label: "Madhavaram Northern Basin", lat: 13.1488, lng: 80.2306 },
];

export const EmergencyReportsPanel: React.FC<EmergencyReportsPanelProps> = ({
  reports,
  onSubmitReport,
}) => {
  const [disasterType, setDisasterType] = useState<DisasterType>("flood");
  const [severity, setSeverity] = useState<SeverityLevel>("high");
  const [locationName, setLocationName] = useState("Adyar Estuary Ward");
  const [lat, setLat] = useState("13.0012");
  const [lng, setLng] = useState("80.2565");
  const [population, setPopulation] = useState("2600");
  const [vulnerableInput, setVulnerableInput] = useState("elderly, hospital patients");
  const [description, setDescription] = useState(
    "Severe tidal surge and urban flooding submerged access roads; local clinic backup generator running low."
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handlePresetChange = (label: string) => {
    setLocationName(label);
    const match = PRESET_LOCATIONS.find((p) => p.label === label);
    if (match) {
      setLat(String(match.lat));
      setLng(String(match.lng));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const parsedLat = Number(lat);
    const parsedLng = Number(lng);
    const parsedPop = Number(population);

    if (!locationName.trim() || locationName.trim().length < 2) {
      setError("Enter a valid location name.");
      return;
    }
    if (Number.isNaN(parsedLat) || Number.isNaN(parsedLng)) {
      setError("Coordinates must be valid numbers.");
      return;
    }
    if (!Number.isFinite(parsedPop) || parsedPop < 1) {
      setError("Affected population must be at least 1.");
      return;
    }
    if (description.trim().length < 10) {
      setError("Description must be at least 10 characters.");
      return;
    }

    setSubmitting(true);
    try {
      await onSubmitReport({
        disaster_type: disasterType,
        location_name: locationName.trim(),
        coordinates: { lat: parsedLat, lng: parsedLng },
        affected_population: Math.round(parsedPop),
        severity,
        description: description.trim(),
        vulnerable_groups: vulnerableInput
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        reported_by: "Operations Desk",
        is_simulated: true,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit emergency incident");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-12">
      {/* Create Incident Form */}
      <form
        onSubmit={handleSubmit}
        className="cmd-panel space-y-3 p-4 lg:col-span-5"
        aria-label="Create Emergency Incident"
      >
        <div className="flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <div className="flex items-center gap-2">
            <FilePlus2 className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#172033]">Create Emergency Incident</h2>
          </div>
          <span className="rounded border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 text-[11px] text-[#64748B]">
            Swarm Intake
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="disaster-type" className="mb-1 block text-xs font-medium text-[#172033]">
              Disaster Type
            </label>
            <select
              id="disaster-type"
              value={disasterType}
              onChange={(e) => setDisasterType(e.target.value as DisasterType)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            >
              <option value="flood">Flood</option>
              <option value="earthquake">Earthquake</option>
              <option value="cyclone">Cyclone</option>
              <option value="landslide">Landslide</option>
              <option value="wildfire">Wildfire</option>
              <option value="infrastructure_collapse">Infrastructure Collapse</option>
            </select>
          </div>

          <div>
            <label htmlFor="incident-severity" className="mb-1 block text-xs font-medium text-[#172033]">
              Severity
            </label>
            <select
              id="incident-severity"
              value={severity}
              onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            >
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="moderate">Moderate</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <div className="mb-1 flex items-center justify-between">
              <label htmlFor="location-name" className="text-xs font-medium text-[#172033]">
                Location
              </label>
              <select
                aria-label="Select preset location"
                onChange={(e) => handlePresetChange(e.target.value)}
                value={PRESET_LOCATIONS.some((p) => p.label === locationName) ? locationName : ""}
                className="rounded border border-[#E5E7EB] bg-[#F8FAFC] px-1.5 py-0.5 text-[10px] text-[#64748B]"
              >
                <option value="" disabled>
                  Presets...
                </option>
                {PRESET_LOCATIONS.map((p) => (
                  <option key={p.label} value={p.label}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <input
              id="location-name"
              type="text"
              value={locationName}
              onChange={(e) => setLocationName(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="affected-pop" className="mb-1 block text-xs font-medium text-[#172033]">
              Affected Population
            </label>
            <input
              id="affected-pop"
              type="number"
              min={1}
              max={5000000}
              value={population}
              onChange={(e) => setPopulation(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="coord-lat" className="mb-1 block text-xs font-medium text-[#172033]">
              Latitude
            </label>
            <input
              id="coord-lat"
              type="text"
              value={lat}
              onChange={(e) => setLat(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 font-mono text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="coord-lng" className="mb-1 block text-xs font-medium text-[#172033]">
              Longitude
            </label>
            <input
              id="coord-lng"
              type="text"
              value={lng}
              onChange={(e) => setLng(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 font-mono text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label htmlFor="vulnerable-groups" className="mb-1 block text-xs font-medium text-[#172033]">
            Vulnerable Groups
          </label>
          <input
            id="vulnerable-groups"
            type="text"
            value={vulnerableInput}
            onChange={(e) => setVulnerableInput(e.target.value)}
            className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="emergency-desc" className="mb-1 block text-xs font-medium text-[#172033]">
            Situation Description
          </label>
          <textarea
            id="emergency-desc"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full rounded-md border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
          />
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#2563EB] px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
        >
          <Send className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{submitting ? "Orchestrating Response..." : "Create & Orchestrate Incident"}</span>
        </button>
      </form>

      {/* Active Incidents List */}
      <div className="cmd-panel p-4 lg:col-span-7">
        <div className="mb-3 flex items-center justify-between border-b border-[#E5E7EB] pb-2.5">
          <h3 className="text-sm font-semibold text-[#172033]">
            Emergency Incidents ({reports.length})
          </h3>
          <span className="text-xs text-[#64748B]">Real-time response tracking</span>
        </div>

        {reports.length === 0 ? (
          <div className="flex h-64 flex-col items-center justify-center rounded-md border border-dashed border-[#E5E7EB] bg-[#F8FAFC] text-center">
            <MapPin className="mb-2 h-5 w-5 text-[#64748B]" />
            <p className="text-sm font-medium text-[#172033]">No active incidents recorded</p>
            <p className="mt-1 text-xs text-[#64748B]">
              Create an incident on the left or run a scenario in Simulation Centre.
            </p>
          </div>
        ) : (
          <div className="space-y-2.5">
            {reports.map((rep) => (
              <div key={rep.id} className="cmd-subpanel p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] text-[#64748B]">{rep.id}</span>
                    <span className="text-xs font-semibold text-[#172033]">{rep.location_name}</span>
                    <span className="rounded border border-[#E5E7EB] bg-white px-1.5 py-0.5 font-mono text-[10px] uppercase text-[#64748B]">
                      {rep.disaster_type}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {rep.severity && (
                      <span
                        className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                          rep.severity === "critical"
                            ? "border-red-200 bg-red-50 text-red-700"
                            : rep.severity === "high"
                            ? "border-amber-200 bg-amber-50 text-amber-700"
                            : "border-blue-200 bg-blue-50 text-[#2563EB]"
                        }`}
                      >
                        {rep.severity} {rep.urgency_score ? `(${rep.urgency_score}/100)` : ""}
                      </span>
                    )}
                    <span className="rounded border border-[#E5E7EB] bg-white px-2 py-0.5 text-[10px] uppercase text-[#64748B]">
                      {rep.status}
                    </span>
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-[#172033]">{rep.description}</p>
                <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-[#64748B]">
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5" />
                    {rep.affected_population.toLocaleString()} affected
                  </span>
                  <span className="font-mono">
                    {rep.coordinates.lat.toFixed(4)}, {rep.coordinates.lng.toFixed(4)}
                  </span>
                  {rep.vulnerable_groups.length > 0 && (
                    <span>Vulnerable: {rep.vulnerable_groups.join(", ")}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
