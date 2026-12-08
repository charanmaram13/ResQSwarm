import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Building2,
  CloudRain,
  Home,
  Layers,
  Loader2,
  MapPin,
  Navigation,
  Truck,
  Warehouse as WarehouseIcon,
} from "lucide-react";
import type {
  Coordinates,
  EmergencyReport,
  EmergencyShelter,
  Hospital,
  OptimizedRoute,
  ReliefPlan,
  RoadBlockage,
  SeverityLevel,
  Vehicle,
  Warehouse,
  WeatherAssessment,
  WeatherRiskLevel,
} from "../types/resqswarm";

interface DisasterMapProps {
  reports: EmergencyReport[];
  warehouses: Warehouse[];
  hospitals?: Hospital[];
  shelters?: EmergencyShelter[];
  vehicles: Vehicle[];
  blockages: RoadBlockage[];
  weatherAssessments?: WeatherAssessment[];
  activeOperation: ReliefPlan | null;
  compact?: boolean;
  onSimulateBlockage?: () => void;
}

type MapsConnectionState = "unconfigured" | "loading" | "connected" | "error";

const SEVERITY_COLOR: Record<SeverityLevel, string> = {
  critical: "#dc2626",
  high: "#d97706",
  moderate: "#2563eb",
  low: "#059669",
};

const WEATHER_OVERLAY_COLOR: Record<WeatherRiskLevel, string> = {
  extreme: "#dc2626",
  high: "#d97706",
  moderate: "#2563eb",
  low: "#059669",
};

interface GoogleMapOverlay {
  setMap: (map: GoogleMapInstance | null) => void;
  addListener?: (eventName: string, handler: (ev?: GoogleMapClickEvent) => void) => void;
}

interface GoogleMapClickEvent {
  latLng?: Coordinates;
}

interface GoogleLatLngBounds {
  extend: (coord: Coordinates) => void;
}

interface GoogleMapInstance {
  fitBounds: (bounds: GoogleLatLngBounds, padding?: number) => void;
}

interface GoogleInfoWindow {
  setContent: (html: string) => void;
  setPosition: (pos: Coordinates) => void;
  open: (options: { anchor?: GoogleMapOverlay; map: GoogleMapInstance } | GoogleMapInstance) => void;
}

interface GoogleMapsNamespace {
  Map: new (el: HTMLElement, options: Record<string, unknown>) => GoogleMapInstance;
  InfoWindow: new () => GoogleInfoWindow;
  LatLngBounds: new () => GoogleLatLngBounds;
  Marker: new (options: Record<string, unknown>) => GoogleMapOverlay;
  Circle: new (options: Record<string, unknown>) => GoogleMapOverlay;
  Polyline: new (options: Record<string, unknown>) => GoogleMapOverlay;
  SymbolPath: {
    CIRCLE: unknown;
    BACKWARD_CLOSED_ARROW: unknown;
  };
  event?: {
    clearInstanceListeners?: (instance: unknown) => void;
  };
}

declare global {
  interface Window {
    google?: { maps?: GoogleMapsNamespace };
    gm_authFailure?: () => void;
  }
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export const DisasterMap: React.FC<DisasterMapProps> = ({
  reports,
  warehouses,
  hospitals = [],
  shelters = [],
  vehicles,
  blockages,
  weatherAssessments = [],
  activeOperation,
  compact = false,
  onSimulateBlockage,
}) => {
  const googleMapsApiKey = (import.meta.env.VITE_GOOGLE_MAPS_API_KEY || "").trim();
  const hasMapsKey = googleMapsApiKey.length > 0;

  const [mapMode, setMapMode] = useState<"tactical" | "google">(
    hasMapsKey ? "google" : "tactical"
  );
  const [mapsStatus, setMapsStatus] = useState<MapsConnectionState>(
    hasMapsKey ? "loading" : "unconfigured"
  );
  const [mapsError, setMapsError] = useState<string | null>(null);
  const [showWeatherOverlay, setShowWeatherOverlay] = useState(true);
  const [selectedLabel, setSelectedLabel] = useState<string | null>(null);
  const [zoom, setZoom] = useState<number>(1);

  const googleMapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<GoogleMapInstance | null>(null);
  const infoWindowRef = useRef<GoogleInfoWindow | null>(null);
  const overlaysRef = useRef<GoogleMapOverlay[]>([]);
  const lastFittedReportSigRef = useRef<string | null>(null);

  const routes: OptimizedRoute[] = activeOperation?.route_plan.routes || [];

  const bounds = useMemo(() => {
    const allCoords: Coordinates[] = [
      ...warehouses.map((w) => w.coordinates),
      ...hospitals.map((h) => h.coordinates),
      ...shelters.map((s) => s.coordinates),
      ...reports.map((r) => r.coordinates),
      ...vehicles.map((v) => v.current_coordinates),
      ...blockages.map((b) => b.coordinates),
    ];
    if (allCoords.length === 0) {
      return { minLat: 12.88, maxLat: 13.18, minLng: 80.04, maxLng: 80.33 };
    }
    const lats = allCoords.map((c) => c.lat);
    const lngs = allCoords.map((c) => c.lng);
    const padLat = Math.max(0.03, (Math.max(...lats) - Math.min(...lats)) * 0.16);
    const padLng = Math.max(0.03, (Math.max(...lngs) - Math.min(...lngs)) * 0.16);
    return {
      minLat: Math.min(...lats) - padLat,
      maxLat: Math.max(...lats) + padLat,
      minLng: Math.min(...lngs) - padLng,
      maxLng: Math.max(...lngs) + padLng,
    };
  }, [warehouses, hospitals, shelters, reports, vehicles, blockages]);

  const project = (c: Coordinates) => {
    const width = 900;
    const height = 460;
    const xPct = (c.lng - bounds.minLng) / Math.max(0.001, bounds.maxLng - bounds.minLng);
    const yPct = 1 - (c.lat - bounds.minLat) / Math.max(0.001, bounds.maxLat - bounds.minLat);
    return {
      x: 45 + xPct * (width - 90),
      y: 35 + yPct * (height - 70),
    };
  };

  // Load Google Maps JS API safely with explicit loading, auth-failure, and timeout fallback
  useEffect(() => {
    if (!hasMapsKey) {
      setMapsStatus("unconfigured");
      setMapMode("tactical");
      return;
    }
    if (mapMode !== "google") return;

    if (window.google?.maps) {
      setMapsStatus("connected");
      setMapsError(null);
      return;
    }

    setMapsStatus("loading");
    setMapsError(null);
    let active = true;

    const prevAuthFailure = window.gm_authFailure;
    window.gm_authFailure = () => {
      if (active) {
        setMapsStatus("error");
        setMapsError(
          "Google Maps authentication failed (check API key restrictions or billing). Vector fallback active."
        );
        setMapMode("tactical");
      }
      if (typeof prevAuthFailure === "function") prevAuthFailure();
    };

    const existing = document.getElementById("google-maps-script") as HTMLScriptElement | null;
    if (existing) {
      const timeoutId = window.setTimeout(() => {
        if (active && !window.google?.maps) {
          setMapsStatus("error");
          setMapsError("Google Maps JS API timed out. Vector fallback active.");
          setMapMode("tactical");
        }
      }, 10000);
      const onLoad = () => {
        window.clearTimeout(timeoutId);
        if (active && window.google?.maps) {
          setMapsStatus("connected");
          setMapsError(null);
        }
      };
      const onError = () => {
        window.clearTimeout(timeoutId);
        if (active) {
          setMapsStatus("error");
          setMapsError("Unable to load Google Maps JS API (network or key blocked). Vector fallback active.");
          setMapMode("tactical");
        }
      };
      existing.addEventListener("load", onLoad);
      existing.addEventListener("error", onError);
      return () => {
        active = false;
        window.clearTimeout(timeoutId);
        existing.removeEventListener("load", onLoad);
        existing.removeEventListener("error", onError);
        window.gm_authFailure = prevAuthFailure;
      };
    }

    const timeoutId = window.setTimeout(() => {
      if (active && !window.google?.maps) {
        setMapsStatus("error");
        setMapsError("Google Maps JS API timed out. Vector fallback active.");
        setMapMode("tactical");
      }
    }, 10000);

    const script = document.createElement("script");
    script.id = "google-maps-script";
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(googleMapsApiKey)}`;
    script.async = true;
    script.defer = true;
    script.onload = () => {
      window.clearTimeout(timeoutId);
      if (!active) return;
      if (window.google?.maps) {
        setMapsStatus("connected");
        setMapsError(null);
      } else {
        setMapsStatus("error");
        setMapsError("Google Maps loaded without maps namespace. Vector fallback active.");
        setMapMode("tactical");
      }
    };
    script.onerror = () => {
      window.clearTimeout(timeoutId);
      if (!active) return;
      setMapsStatus("error");
      setMapsError("Unable to load Google Maps JS API (network or key blocked). Vector fallback active.");
      setMapMode("tactical");
    };
    document.head.appendChild(script);

    return () => {
      active = false;
      window.clearTimeout(timeoutId);
      window.gm_authFailure = prevAuthFailure;
    };
  }, [mapMode, hasMapsKey, googleMapsApiKey]);

  // Initialize Google Map once and update interactive markers & OR-Tools polylines cleanly
  useEffect(() => {
    if (
      mapMode !== "google" ||
      mapsStatus !== "connected" ||
      !googleMapContainerRef.current ||
      !window.google?.maps
    ) {
      return;
    }

    const g = window.google.maps;

    if (!mapInstanceRef.current) {
      mapInstanceRef.current = new g.Map(googleMapContainerRef.current, {
        center: { lat: 13.02, lng: 80.19 },
        zoom: 11,
        mapTypeControl: false,
        streetViewControl: false,
        fullscreenControl: true,
      });
      infoWindowRef.current = new g.InfoWindow();
      lastFittedReportSigRef.current = null;
    }

    const map = mapInstanceRef.current;
    const infoWindow = infoWindowRef.current;

    // Clear previous overlays and their listeners without recreating map instance
    overlaysRef.current.forEach((ov) => {
      g.event?.clearInstanceListeners?.(ov);
      ov.setMap(null);
    });
    overlaysRef.current = [];

    const latLngBounds = new g.LatLngBounds();
    let pointCount = 0;

    const bindPopup = (marker: GoogleMapOverlay, summary: string, html: string) => {
      marker.addListener?.("click", () => {
        setSelectedLabel(summary);
        if (infoWindow) {
          infoWindow.setContent(`<div style="font-family:Inter,sans-serif;color:#172033;font-size:12px;line-height:1.4;max-width:240px;">${html}</div>`);
          infoWindow.open({ anchor: marker, map });
        }
      });
    };

    // 1. Warehouses
    warehouses.forEach((wh) => {
      const totalStock = Object.values(wh.inventory).reduce((a, b) => a + b, 0);
      const marker = new g.Marker({
        position: wh.coordinates,
        map,
        title: `Warehouse: ${wh.name}`,
        label: { text: "W", color: "#ffffff", fontSize: "10px", fontWeight: "700" },
        icon: {
          path: g.SymbolPath.CIRCLE,
          scale: 10,
          fillColor: "#059669",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
      });
      const summary = `Warehouse: ${wh.name} — Stock: ${totalStock.toLocaleString()} units`;
      bindPopup(
        marker,
        summary,
        `<strong>${escapeHtml(wh.name)}</strong><br/>Total Stock: ${totalStock.toLocaleString()} units<br/>Water: ${wh.inventory.water_liters.toLocaleString()}L · Med: ${wh.inventory.medical_kits}`
      );
      overlaysRef.current.push(marker);
      latLngBounds.extend(wh.coordinates);
      pointCount += 1;
    });

    // 2. Hospitals
    hospitals.forEach((hosp) => {
      const marker = new g.Marker({
        position: hosp.coordinates,
        map,
        title: `Hospital: ${hosp.name}`,
        label: { text: "H", color: "#ffffff", fontSize: "10px", fontWeight: "700" },
        icon: {
          path: g.SymbolPath.CIRCLE,
          scale: 10,
          fillColor: "#0284c7",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
      });
      const summary = `Hospital: ${hosp.name} — ${hosp.available_beds}/${hosp.bed_capacity} beds free`;
      bindPopup(
        marker,
        summary,
        `<strong>${escapeHtml(hosp.name)}</strong><br/>Available Beds: ${hosp.available_beds}/${hosp.bed_capacity}<br/>Trauma Ready: ${hosp.trauma_ready ? "Yes" : "No"}`
      );
      overlaysRef.current.push(marker);
      latLngBounds.extend(hosp.coordinates);
      pointCount += 1;
    });

    // 3. Emergency Shelters
    shelters.forEach((sh) => {
      const marker = new g.Marker({
        position: sh.coordinates,
        map,
        title: `Shelter: ${sh.name}`,
        label: { text: "S", color: "#ffffff", fontSize: "10px", fontWeight: "700" },
        icon: {
          path: g.SymbolPath.CIRCLE,
          scale: 9,
          fillColor: "#7c3aed",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
      });
      const summary = `Shelter: ${sh.name} — Occupancy ${sh.current_occupancy}/${sh.capacity}`;
      bindPopup(
        marker,
        summary,
        `<strong>${escapeHtml(sh.name)}</strong><br/>Occupancy: ${sh.current_occupancy}/${sh.capacity}`
      );
      overlaysRef.current.push(marker);
      latLngBounds.extend(sh.coordinates);
      pointCount += 1;
    });

    // 4. Disaster Incidents
    reports.forEach((rep) => {
      const sev = rep.severity || "high";
      const color = SEVERITY_COLOR[sev];
      const radiusCircle = new g.Circle({
        center: rep.coordinates,
        radius: sev === "critical" ? 2200 : 1500,
        fillColor: color,
        fillOpacity: 0.12,
        strokeColor: color,
        strokeOpacity: 0.45,
        strokeWeight: 1,
        map,
      });
      overlaysRef.current.push(radiusCircle);

      const marker = new g.Marker({
        position: rep.coordinates,
        map,
        title: `${rep.location_name} (${sev.toUpperCase()})`,
        icon: {
          path: g.SymbolPath.CIRCLE,
          scale: sev === "critical" ? 12 : 10,
          fillColor: color,
          fillOpacity: 0.95,
          strokeColor: "#ffffff",
          strokeWeight: 2,
        },
      });
      const summary = `Incident: ${rep.location_name} [${sev.toUpperCase()}] — ${rep.affected_population.toLocaleString()} affected`;
      bindPopup(
        marker,
        summary,
        `<strong>${escapeHtml(rep.location_name)}</strong><br/>Severity: <strong>${escapeHtml(sev.toUpperCase())}</strong><br/>Type: ${escapeHtml(rep.disaster_type)}<br/>Affected: ${rep.affected_population.toLocaleString()}`
      );
      overlaysRef.current.push(marker);
      latLngBounds.extend(rep.coordinates);
      pointCount += 1;
    });

    // 5. Response Vehicles
    vehicles.forEach((veh) => {
      const isActive = veh.status === "en_route" || veh.status === "delivering";
      const marker = new g.Marker({
        position: veh.current_coordinates,
        map,
        title: `Vehicle ${veh.callsign} (${veh.status.toUpperCase()})`,
        label: {
          text: veh.callsign.slice(-2),
          color: "#ffffff",
          fontSize: "9px",
          fontWeight: "700",
        },
        icon: {
          path: g.SymbolPath.BACKWARD_CLOSED_ARROW,
          scale: 6,
          fillColor: isActive ? "#2563eb" : "#475569",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 1.5,
        },
      });
      const summary = `Vehicle ${veh.callsign} (${veh.status.toUpperCase()}) — Capacity ${veh.capacity_units} units`;
      bindPopup(
        marker,
        summary,
        `<strong>${escapeHtml(veh.callsign)}</strong><br/>Type: ${escapeHtml(veh.vehicle_type.replace(/_/g, " "))}<br/>Status: ${escapeHtml(veh.status.toUpperCase())}<br/>Capacity: ${veh.capacity_units} units${veh.assigned_location_name ? `<br/>Target: ${escapeHtml(veh.assigned_location_name)}` : ""}`
      );
      overlaysRef.current.push(marker);
      latLngBounds.extend(veh.current_coordinates);
      pointCount += 1;
    });

    // Weather Risk Overlays
    if (showWeatherOverlay) {
      weatherAssessments.forEach((wa) => {
        const wColor = WEATHER_OVERLAY_COLOR[wa.risk_level];
        const circle = new g.Circle({
          center: wa.coordinates,
          radius: wa.risk_level === "extreme" ? 3400 : 2500,
          fillColor: wColor,
          fillOpacity: 0.1,
          strokeColor: wColor,
          strokeOpacity: 0.4,
          strokeWeight: 1.2,
          map,
        });
        overlaysRef.current.push(circle);
      });
    }

    // Active Road Closures
    blockages
      .filter((b) => b.active)
      .forEach((blk) => {
        const marker = new g.Marker({
          position: blk.coordinates,
          map,
          title: `Road Closure: ${blk.name}`,
          label: { text: "X", color: "#ffffff", fontSize: "10px", fontWeight: "700" },
          icon: {
            path: g.SymbolPath.CIRCLE,
            scale: 9,
            fillColor: "#dc2626",
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2,
          },
        });
        const summary = `Road Closure: ${blk.name} (${blk.reason})`;
        bindPopup(
          marker,
          summary,
          `<strong>Road Closure</strong><br/>${escapeHtml(blk.name)}<br/>${escapeHtml(blk.reason)}`
        );
        overlaysRef.current.push(marker);
        latLngBounds.extend(blk.coordinates);
      });

    // OR-Tools Routes as Polylines
    routes.forEach((rt) => {
      const isRerouted = rt.avoids_blockages.length > 0;
      const polyline = new g.Polyline({
        path: rt.waypoints.map((w) => w.coordinates),
        geodesic: true,
        strokeColor: isRerouted ? "#d97706" : "#2563eb",
        strokeOpacity: 0.92,
        strokeWeight: 4,
        map,
      });
      polyline.addListener?.("click", (ev?: GoogleMapClickEvent) => {
        const summary = `${rt.route_id} (${rt.vehicle_callsign}): ${rt.origin_name} -> ${rt.destination_name} (${rt.total_distance_km} km, ${rt.estimated_duration_min} min)`;
        setSelectedLabel(summary);
        if (infoWindow && ev?.latLng) {
          infoWindow.setPosition(ev.latLng);
          infoWindow.setContent(
            `<div style="font-family:Inter,sans-serif;color:#172033;font-size:12px;line-height:1.4;"><strong>${escapeHtml(rt.route_id)}</strong> · ${escapeHtml(rt.vehicle_callsign)}<br/>${escapeHtml(rt.origin_name)} &rarr; ${escapeHtml(rt.destination_name)}<br/>${rt.total_distance_km} km · ETA ${rt.estimated_duration_min} min${isRerouted ? "<br/><span style='color:#b45309'>Detour avoiding closure</span>" : ""}</div>`
          );
          infoWindow.open(map);
        }
      });
      overlaysRef.current.push(polyline);
    });

    const reportSig = reports.map((r) => r.id).join(",");
    if (pointCount > 1 && lastFittedReportSigRef.current !== reportSig) {
      map.fitBounds(latLngBounds, 40);
      lastFittedReportSigRef.current = reportSig;
    }
  }, [
    mapMode,
    mapsStatus,
    warehouses,
    hospitals,
    shelters,
    reports,
    vehicles,
    blockages,
    routes,
    weatherAssessments,
    showWeatherOverlay,
  ]);

  // Reset map instance & listeners when switching away from Google Maps or unmounting
  useEffect(() => {
    const clearOverlays = () => {
      const clearListeners = window.google?.maps?.event?.clearInstanceListeners;
      overlaysRef.current.forEach((ov) => {
        clearListeners?.(ov);
        ov.setMap(null);
      });
      overlaysRef.current = [];
      mapInstanceRef.current = null;
      infoWindowRef.current = null;
      lastFittedReportSigRef.current = null;
    };

    if (mapMode !== "google") {
      clearOverlays();
    }
    return () => {
      clearOverlays();
    };
  }, [mapMode]);

  const mapHeightClass = compact ? "h-[340px]" : "h-[480px]";

  const connectionBadge =
    mapsStatus === "connected"
      ? { label: "Google Maps Connected", cls: "border-emerald-200 bg-emerald-50 text-emerald-700" }
      : mapsStatus === "loading"
      ? { label: "Loading Google Maps...", cls: "border-blue-200 bg-blue-50 text-[#2563EB]" }
      : mapsStatus === "error"
      ? { label: "Maps Error · Vector Fallback", cls: "border-red-200 bg-red-50 text-red-700" }
      : { label: "Vector Map (No Maps Key)", cls: "border-[#E5E7EB] bg-[#F8FAFC] text-[#64748B]" };

  return (
    <section className="cmd-panel flex flex-col overflow-hidden" aria-label="Live Emergency Map">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <MapPin className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[#172033]">Live Emergency Map</h2>
          <span
            className={`rounded border px-2 py-0.5 font-mono text-[10px] font-medium ${connectionBadge.cls}`}
            role="status"
          >
            {connectionBadge.label}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {weatherAssessments.length > 0 && (
            <button
              type="button"
              onClick={() => setShowWeatherOverlay((v) => !v)}
              className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-xs font-medium ${
                showWeatherOverlay
                  ? "border-blue-200 bg-blue-50 text-[#2563EB]"
                  : "border-[#E5E7EB] bg-white text-[#64748B]"
              }`}
            >
              <CloudRain className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Weather Layer</span>
            </button>
          )}

          {onSimulateBlockage && activeOperation && (
            <button
              type="button"
              onClick={onSimulateBlockage}
              className="inline-flex items-center gap-1 rounded border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-100"
            >
              <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Simulate Road Closure</span>
            </button>
          )}

          {hasMapsKey && mapsStatus !== "error" && (
            <button
              type="button"
              onClick={() => setMapMode((m) => (m === "google" ? "tactical" : "google"))}
              className="inline-flex items-center gap-1 rounded border border-[#E5E7EB] bg-white px-2.5 py-1 text-xs text-[#172033] hover:bg-[#F8FAFC]"
            >
              <Layers className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{mapMode === "google" ? "Vector View" : "Google Maps"}</span>
            </button>
          )}

          {mapMode === "tactical" && (
            <div className="flex items-center rounded border border-[#E5E7EB] bg-[#F8FAFC] text-xs">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.8, Number((z - 0.15).toFixed(2))))}
                className="px-2 py-0.5 text-[#64748B] hover:text-[#172033]"
                aria-label="Zoom out map"
              >
                -
              </button>
              <span className="border-x border-[#E5E7EB] px-2 font-mono text-[11px] text-[#172033]">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))}
                className="px-2 py-0.5 text-[#64748B] hover:text-[#172033]"
                aria-label="Zoom in map"
              >
                +
              </button>
            </div>
          )}
        </div>
      </div>

      {mapsError && (
        <div
          role="alert"
          className="flex items-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-xs text-amber-800"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span>{mapsError}</span>
        </div>
      )}

      {/* Map Canvas */}
      <div className={`relative w-full bg-[#F8FAFC] ${mapHeightClass}`}>
        {mapMode === "google" ? (
          <>
            <div ref={googleMapContainerRef} className="h-full w-full" />
            {mapsStatus === "loading" && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#F8FAFC]/90 text-xs text-[#64748B]">
                <Loader2 className="mb-2 h-5 w-5 animate-spin text-[#2563EB]" />
                <span>Connecting to Google Maps Platform...</span>
              </div>
            )}
          </>
        ) : (
          <svg
            viewBox="0 0 900 460"
            className="h-full w-full select-none"
            role="img"
            aria-label="Interactive light-themed regional emergency map showing disaster locations, affected regions, hospitals, relief warehouses, emergency shelters, rescue vehicles, and optimized delivery routes"
          >
            <defs>
              <pattern id="lightGrid" width="45" height="45" patternUnits="userSpaceOnUse">
                <path
                  d="M 45 0 L 0 0 0 45"
                  fill="none"
                  stroke="#E2E8F0"
                  strokeWidth="1"
                />
              </pattern>
            </defs>

            <rect width="900" height="460" fill="#F8FAFC" />
            <rect width="900" height="460" fill="url(#lightGrid)" />

            <g transform={`translate(${450 * (1 - zoom)}, ${230 * (1 - zoom)}) scale(${zoom})`}>
              {/* Basin river & arterial guide */}
              <path
                d="M 760 0 C 745 120, 770 250, 735 460"
                fill="none"
                stroke="#DBEAFE"
                strokeWidth="18"
              />
              <path
                d="M 110 290 Q 380 265, 755 245"
                fill="none"
                stroke="#E0F2FE"
                strokeWidth="8"
              />

              {/* Weather Risk Overlays */}
              {showWeatherOverlay &&
                weatherAssessments.map((wa) => {
                  const p = project(wa.coordinates);
                  const wColor = WEATHER_OVERLAY_COLOR[wa.risk_level];
                  const rad = wa.risk_level === "extreme" ? 56 : wa.risk_level === "high" ? 46 : 36;
                  return (
                    <g key={`wx-${wa.location_id}`}>
                      <circle
                        cx={p.x}
                        cy={p.y}
                        r={rad}
                        fill={wColor}
                        fillOpacity={0.07}
                        stroke={wColor}
                        strokeOpacity={0.35}
                        strokeDasharray="4 3"
                        strokeWidth={1.2}
                      />
                    </g>
                  );
                })}

              {/* Delivery Routes */}
              {routes.map((rt) => {
                const pts = rt.waypoints.map((w) => project(w.coordinates));
                const pathD = pts
                  .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
                  .join(" ");
                const isRerouted = rt.avoids_blockages.length > 0;
                return (
                  <g key={rt.route_id}>
                    <path
                      d={pathD}
                      fill="none"
                      stroke={isRerouted ? "#D97706" : "#2563EB"}
                      strokeWidth={isRerouted ? 3 : 2.5}
                      strokeDasharray={rt.status === "completed" ? "none" : "7 4"}
                    />
                    {pts.slice(1, -1).map((detourPt, i) => (
                      <g key={`${rt.route_id}-detour-${i}`}>
                        <circle cx={detourPt.x} cy={detourPt.y} r={4.5} fill="#D97706" />
                        <text
                          x={detourPt.x + 7}
                          y={detourPt.y - 5}
                          fill="#B45309"
                          fontSize="9.5"
                          fontFamily="JetBrains Mono, monospace"
                        >
                          Detour
                        </text>
                      </g>
                    ))}
                  </g>
                );
              })}

              {/* Emergency Shelters */}
              {shelters.map((sh) => {
                const p = project(sh.coordinates);
                return (
                  <g
                    key={sh.id}
                    className="cursor-pointer"
                    onClick={() =>
                      setSelectedLabel(
                        `Shelter: ${sh.name} — Occupancy ${sh.current_occupancy}/${sh.capacity}`
                      )
                    }
                  >
                    <polygon
                      points={`${p.x},${p.y - 8} ${p.x + 8},${p.y + 6} ${p.x - 8},${p.y + 6}`}
                      fill="#EDE9FE"
                      stroke="#7C3AED"
                      strokeWidth={1.8}
                    />
                    <text
                      x={p.x}
                      y={p.y + 18}
                      textAnchor="middle"
                      fill="#5B21B6"
                      fontSize="9"
                      fontWeight="500"
                    >
                      {sh.name.split(" ")[0]} Shelter
                    </text>
                  </g>
                );
              })}

              {/* Hospitals */}
              {hospitals.map((hosp) => {
                const p = project(hosp.coordinates);
                return (
                  <g
                    key={hosp.id}
                    className="cursor-pointer"
                    onClick={() =>
                      setSelectedLabel(
                        `Hospital: ${hosp.name} — ${hosp.available_beds}/${hosp.bed_capacity} beds free`
                      )
                    }
                  >
                    <circle
                      cx={p.x}
                      cy={p.y}
                      r={8}
                      fill="#E0F2FE"
                      stroke="#0284C7"
                      strokeWidth={1.8}
                    />
                    <text
                      x={p.x}
                      y={p.y + 3}
                      textAnchor="middle"
                      fill="#0369A1"
                      fontSize="10"
                      fontWeight="bold"
                    >
                      H
                    </text>
                    <text
                      x={p.x}
                      y={p.y + 19}
                      textAnchor="middle"
                      fill="#0369A1"
                      fontSize="9"
                      fontWeight="500"
                    >
                      {hosp.name.split(" ")[0]} Hosp
                    </text>
                  </g>
                );
              })}

              {/* Relief Warehouses */}
              {warehouses.map((wh) => {
                const p = project(wh.coordinates);
                return (
                  <g
                    key={wh.id}
                    className="cursor-pointer"
                    onClick={() =>
                      setSelectedLabel(
                        `Warehouse: ${wh.name} — Stock: ${Object.values(wh.inventory)
                          .reduce((a, b) => a + b, 0)
                          .toLocaleString()} units`
                      )
                    }
                  >
                    <rect
                      x={p.x - 8}
                      y={p.y - 8}
                      width={16}
                      height={16}
                      rx={3}
                      fill="#ECFDF5"
                      stroke="#059669"
                      strokeWidth={2}
                    />
                    <text
                      x={p.x}
                      y={p.y + 3.5}
                      textAnchor="middle"
                      fill="#047857"
                      fontSize="9.5"
                      fontWeight="bold"
                    >
                      W
                    </text>
                    <text
                      x={p.x}
                      y={p.y + 20}
                      textAnchor="middle"
                      fill="#065F46"
                      fontSize="10"
                      fontWeight="600"
                    >
                      {wh.name.split(" (")[0]}
                    </text>
                  </g>
                );
              })}

              {/* Blocked Roads */}
              {blockages
                .filter((b) => b.active)
                .map((blk) => {
                  const p = project(blk.coordinates);
                  return (
                    <g
                      key={blk.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedLabel(`Road Closure: ${blk.name} (${blk.reason})`)}
                    >
                      <circle cx={p.x} cy={p.y} r={11} fill="#FEE2E2" stroke="#DC2626" strokeWidth={1.5} />
                      <line x1={p.x - 5} y1={p.y - 5} x2={p.x + 5} y2={p.y + 5} stroke="#DC2626" strokeWidth={2} />
                      <line x1={p.x + 5} y1={p.y - 5} x2={p.x - 5} y2={p.y + 5} stroke="#DC2626" strokeWidth={2} />
                      <text x={p.x + 14} y={p.y + 3} fill="#B91C1C" fontSize="9.5" fontWeight="600">
                        Blocked
                      </text>
                    </g>
                  );
                })}

              {/* Affected Regions & Disaster Locations */}
              {reports.map((rep) => {
                const p = project(rep.coordinates);
                const sev = rep.severity || "high";
                const color = SEVERITY_COLOR[sev];
                const radius = sev === "critical" ? 12 : sev === "high" ? 10 : 8.5;
                return (
                  <g
                    key={rep.id}
                    className="cursor-pointer"
                    onClick={() =>
                      setSelectedLabel(
                        `Incident: ${rep.location_name} [${sev.toUpperCase()}] — ${rep.affected_population.toLocaleString()} affected`
                      )
                    }
                  >
                    <circle cx={p.x} cy={p.y} r={radius + 14} fill={color} fillOpacity={0.11} />
                    <circle
                      cx={p.x}
                      cy={p.y}
                      r={radius}
                      fill={color}
                      stroke="#FFFFFF"
                      strokeWidth={2}
                    />
                    <text
                      x={p.x}
                      y={p.y - radius - 6}
                      textAnchor="middle"
                      fill="#172033"
                      fontSize="10.5"
                      fontWeight="600"
                    >
                      {rep.location_name}
                    </text>
                    <text
                      x={p.x}
                      y={p.y + radius + 13}
                      textAnchor="middle"
                      fill={color}
                      fontSize="9"
                      fontFamily="JetBrains Mono, monospace"
                      fontWeight="600"
                    >
                      {sev.toUpperCase()} ({rep.affected_population.toLocaleString()})
                    </text>
                  </g>
                );
              })}

              {/* Rescue Vehicles */}
              {vehicles.map((veh, idx) => {
                const p = project(veh.current_coordinates);
                const offset = veh.status === "available" ? (idx % 2 === 0 ? -12 : 12) : 0;
                const isMoving = veh.status === "en_route" || veh.status === "delivering";
                return (
                  <g
                    key={veh.id}
                    className="cursor-pointer"
                    onClick={() =>
                      setSelectedLabel(
                        `Vehicle ${veh.callsign} (${veh.status.toUpperCase()}) — Capacity ${veh.capacity_units} units`
                      )
                    }
                  >
                    <rect
                      x={p.x + offset - 8}
                      y={p.y + (veh.status === "available" ? -22 : -7)}
                      width={16}
                      height={14}
                      rx={3}
                      fill={isMoving ? "#2563EB" : "#FFFFFF"}
                      stroke={isMoving ? "#1D4ED8" : "#475569"}
                      strokeWidth={1.5}
                    />
                    <text
                      x={p.x + offset}
                      y={p.y + (veh.status === "available" ? -12 : 3)}
                      textAnchor="middle"
                      fill={isMoving ? "#FFFFFF" : "#172033"}
                      fontSize="8"
                      fontFamily="JetBrains Mono, monospace"
                      fontWeight="600"
                    >
                      {veh.callsign.slice(-2)}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>
        )}

        {selectedLabel && (
          <div className="absolute bottom-3 left-3 rounded-md border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs font-medium text-[#172033] shadow-sm">
            {selectedLabel}
          </div>
        )}
      </div>

      {/* Clean Legend */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-[#E5E7EB] bg-white px-4 py-2 text-[11px] text-[#64748B]">
        <span className="inline-flex items-center gap-1">
          <MapPin className="h-3.5 w-3.5 text-red-600" /> Disaster Incident
        </span>
        <span className="inline-flex items-center gap-1">
          <WarehouseIcon className="h-3.5 w-3.5 text-emerald-600" /> Warehouse
        </span>
        <span className="inline-flex items-center gap-1">
          <Building2 className="h-3.5 w-3.5 text-sky-600" /> Hospital
        </span>
        <span className="inline-flex items-center gap-1">
          <Home className="h-3.5 w-3.5 text-violet-600" /> Shelter
        </span>
        <span className="inline-flex items-center gap-1">
          <Truck className="h-3.5 w-3.5 text-[#2563EB]" /> Response Vehicle
        </span>
        <span className="inline-flex items-center gap-1">
          <Navigation className="h-3.5 w-3.5 text-[#2563EB]" /> Primary Route
        </span>
        <span className="inline-flex items-center gap-1">
          <Navigation className="h-3.5 w-3.5 text-amber-600" /> Detour / Blocked
        </span>
      </div>
    </section>
  );
};
