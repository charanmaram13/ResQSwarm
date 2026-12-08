"""Weather retrieval & deterministic flood-risk weather service with live/cached/simulated labeling."""

from __future__ import annotations

import logging
import time
from typing import Dict, Optional, Tuple

import httpx

from app.config import Settings, get_settings
from app.models.schemas import (
    Coordinates,
    EmergencyReport,
    WeatherAssessment,
    WeatherDataSource,
    WeatherRiskLevel,
)

logger = logging.getLogger(__name__)

# Deterministic baseline profiles keyed by location keyword for offline/demo reproducibility
_BASELINE_WEATHER_PROFILES: Dict[str, Dict[str, float]] = {
    "velachery": {
        "temperature_c": 26.4,
        "rainfall_mm_hr": 54.0,
        "forecast_6h_rainfall_mm": 168.0,
        "precipitation_prob_pct": 95,
        "wind_kmh": 38.0,
    },
    "mudichur": {
        "temperature_c": 26.1,
        "rainfall_mm_hr": 46.0,
        "forecast_6h_rainfall_mm": 144.0,
        "precipitation_prob_pct": 92,
        "wind_kmh": 34.0,
    },
    "harbour": {
        "temperature_c": 27.0,
        "rainfall_mm_hr": 32.0,
        "forecast_6h_rainfall_mm": 105.0,
        "precipitation_prob_pct": 88,
        "wind_kmh": 46.0,
    },
}


class WeatherService:
    """Fetches live weather when OPENWEATHER_API_KEY is configured, otherwise uses simulated baselines."""

    CACHE_TTL_SECONDS = 300.0

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._cache: Dict[str, Tuple[float, Dict[str, float]]] = {}

    @property
    def is_live_configured(self) -> bool:
        return self.settings.has_weather_key

    def _classify_risk(
        self, rainfall_mm_hr: float, forecast_6h_mm: float, location_name: str
    ) -> tuple[WeatherRiskLevel, str, str]:
        name_l = location_name.lower()
        if rainfall_mm_hr >= 70.0 or forecast_6h_mm >= 200.0:
            return (
                WeatherRiskLevel.EXTREME,
                "escalating",
                (
                    f"Extreme cloudburst intensity ({rainfall_mm_hr:.1f} mm/hr; {forecast_6h_mm:.0f} mm in 6h) "
                    f"exceeds urban stormwater drainage capacity in {location_name}, driving rapid inundation."
                ),
            )
        if rainfall_mm_hr >= 42.0 or forecast_6h_mm >= 130.0:
            basin_note = "low-lying marshland & canal saturation" if "velachery" in name_l or "mudichur" in name_l else "coastal tidal backflow"
            return (
                WeatherRiskLevel.HIGH,
                "rising",
                (
                    f"Sustained heavy rainfall ({rainfall_mm_hr:.1f} mm/hr) combined with {basin_note} "
                    f"is increasing flood depth and threatening road access."
                ),
            )
        if rainfall_mm_hr >= 18.0 or forecast_6h_mm >= 60.0:
            return (
                WeatherRiskLevel.MODERATE,
                "rising",
                f"Persistent moderate precipitation ({rainfall_mm_hr:.1f} mm/hr) elevates surface runoff risk.",
            )
        return (
            WeatherRiskLevel.LOW,
            "stable",
            "Light rainfall within normal drainage thresholds.",
        )

    def _fetch_openweather(self, coords: Coordinates) -> Tuple[Optional[Dict[str, float]], WeatherDataSource]:
        key = f"{coords.lat:.3f},{coords.lng:.3f}"
        now = time.monotonic()
        if key in self._cache:
            ts, cached = self._cache[key]
            if now - ts < self.CACHE_TTL_SECONDS:
                return cached, WeatherDataSource.CACHED

        if not self.settings.has_weather_key:
            return None, WeatherDataSource.SIMULATED

        try:
            url = "https://api.openweathermap.org/data/2.5/weather"
            params = {
                "lat": coords.lat,
                "lon": coords.lng,
                "appid": self.settings.openweather_api_key,
                "units": "metric",
            }
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            rain_1h = float(data.get("rain", {}).get("1h", 0.0) or 0.0)
            temp_c = float(data.get("main", {}).get("temp", 27.0))
            wind_kmh = round(float(data.get("wind", {}).get("speed", 4.0)) * 3.6, 1)
            clouds = int(data.get("clouds", {}).get("all", 60))
            metrics = {
                "temperature_c": round(temp_c, 1),
                "rainfall_mm_hr": round(rain_1h, 1),
                "forecast_6h_rainfall_mm": round(max(rain_1h * 4.2, 12.0 if clouds > 70 else 2.0), 1),
                "precipitation_prob_pct": min(100, max(20, clouds)),
                "wind_kmh": wind_kmh,
            }
            self._cache[key] = (now, metrics)
            return metrics, WeatherDataSource.LIVE
        except Exception as exc:
            logger.warning("Live weather API unavailable, falling back to simulated weather: %s", exc)
            return None, WeatherDataSource.SIMULATED

    def assess_location_weather(
        self,
        report: EmergencyReport,
        rainfall_multiplier: float = 1.0,
    ) -> WeatherAssessment:
        """
        Return weather intelligence for a report location.
        When rainfall_multiplier != 1.0 (What-If scenario), strictly label as SIMULATED.
        """
        source = WeatherDataSource.SIMULATED
        metrics: Optional[Dict[str, float]] = None

        if rainfall_multiplier == 1.0 and self.settings.has_weather_key:
            metrics, source = self._fetch_openweather(report.coordinates)

        if metrics is None:
            source = WeatherDataSource.SIMULATED
            loc_lower = report.location_name.lower()
            matched = None
            for keyword, profile in _BASELINE_WEATHER_PROFILES.items():
                if keyword in loc_lower:
                    matched = dict(profile)
                    break
            if matched is None:
                # Deterministic fallback based on coordinates & disaster type
                matched = {
                    "temperature_c": 26.8,
                    "rainfall_mm_hr": 38.0 if report.disaster_type.value == "flood" else 14.0,
                    "forecast_6h_rainfall_mm": 122.0 if report.disaster_type.value == "flood" else 42.0,
                    "precipitation_prob_pct": 90 if report.disaster_type.value == "flood" else 55,
                    "wind_kmh": 35.0,
                }
            metrics = matched

        rain = round(metrics["rainfall_mm_hr"] * rainfall_multiplier, 1)
        forecast_6h = round(metrics["forecast_6h_rainfall_mm"] * rainfall_multiplier, 1)
        wind = round(metrics["wind_kmh"] * (1.0 + (rainfall_multiplier - 1.0) * 0.35), 1)
        prob = min(100, int(round(metrics["precipitation_prob_pct"])))

        risk_level, trend, reason = self._classify_risk(rain, forecast_6h, report.location_name)
        if rainfall_multiplier > 1.0:
            trend = "escalating"
            reason = (
                f"[WHAT-IF +{int((rainfall_multiplier - 1) * 100)}% RAINFALL SURGE] "
                + reason
            )

        return WeatherAssessment(
            location_id=report.id,
            location_name=report.location_name,
            coordinates=report.coordinates,
            temperature_c=round(metrics["temperature_c"], 1),
            rainfall_mm_hr=rain,
            forecast_6h_rainfall_mm=forecast_6h,
            precipitation_prob_pct=prob,
            wind_kmh=wind,
            risk_level=risk_level,
            risk_trend=trend,
            risk_reason=reason,
            data_source=source,
        )
