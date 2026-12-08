"""Google Maps / Road Graph distance & routing helper with deterministic fallback."""

from __future__ import annotations

import logging
import math
from typing import Dict, List, Optional, Tuple

import httpx

from app.config import Settings, get_settings
from app.models.schemas import Coordinates, RoadBlockage

logger = logging.getLogger(__name__)


def haversine_km(a: Coordinates, b: Coordinates) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    lat1, lon1 = math.radians(a.lat), math.radians(a.lng)
    lat2, lon2 = math.radians(b.lat), math.radians(b.lng)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)), 2)


class MapsService:
    """Computes road distances and detour waypoints, using Google Maps API if configured."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    @property
    def is_live(self) -> bool:
        return self.settings.has_maps_key

    def compute_segment_distance_km(
        self,
        origin: Coordinates,
        destination: Coordinates,
        origin_id: str,
        dest_id: str,
        blockages: List[RoadBlockage],
    ) -> Tuple[float, List[Coordinates], List[str]]:
        """
        Return (distance_km, intermediate_waypoints, avoided_blockage_names).
        If an active blockage lies along the corridor, adds a realistic detour waypoint and penalty.
        """
        base_km = max(1.2, round(haversine_km(origin, destination) * 1.24, 2))
        avoided: List[str] = []
        detour_waypoints: List[Coordinates] = []

        for blk in blockages:
            if not blk.active:
                continue
            matches_nodes = (
                (blk.from_node == origin_id and blk.to_node == dest_id)
                or (blk.from_node == dest_id and blk.to_node == origin_id)
            )
            near_corridor = self._point_near_segment(blk.coordinates, origin, destination, threshold_km=3.2)
            if matches_nodes or near_corridor:
                avoided.append(blk.name)
                # Compute deterministic lateral bypass point around flooded corridor
                mid_lat = (origin.lat + destination.lat) / 2.0
                mid_lng = (origin.lng + destination.lng) / 2.0
                dlat = destination.lat - origin.lat
                dlng = destination.lng - origin.lng
                # Perpendicular offset (~0.028 deg ~ 3.1 km bypass)
                norm = math.hypot(dlat, dlng) or 1.0
                offset_lat = (-dlng / norm) * 0.026
                offset_lng = (dlat / norm) * 0.026
                detour_waypoints.append(
                    Coordinates(
                        lat=round(mid_lat + offset_lat, 5),
                        lng=round(mid_lng + offset_lng, 5),
                    )
                )
                base_km = round(base_km * 1.38 + 3.4, 2)

        if self.is_live and not avoided:
            try:
                live_km = self._fetch_google_distance_km(origin, destination)
                if live_km is not None:
                    base_km = live_km
            except Exception as exc:
                logger.warning("Google Maps API fallback to graph distance: %s", exc)

        return base_km, detour_waypoints, avoided

    def _fetch_google_distance_km(self, origin: Coordinates, destination: Coordinates) -> Optional[float]:
        url = "https://maps.googleapis.com/maps/api/distancematrix/json"
        params = {
            "origins": f"{origin.lat},{origin.lng}",
            "destinations": f"{destination.lat},{destination.lng}",
            "mode": "driving",
            "key": self.settings.google_maps_server_api_key,
        }
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            rows = data.get("rows", [])
            if rows and rows[0].get("elements"):
                el = rows[0]["elements"][0]
                if el.get("status") == "OK":
                    meters = el["distance"]["value"]
                    return round(meters / 1000.0, 2)
        return None

    @staticmethod
    def _point_near_segment(p: Coordinates, a: Coordinates, b: Coordinates, threshold_km: float) -> bool:
        ab = haversine_km(a, b)
        if ab == 0:
            return haversine_km(p, a) <= threshold_km
        ap = haversine_km(a, p)
        bp = haversine_km(b, p)
        # Triangle inequality excess approximates detour distance through p
        return (ap + bp - ab) <= threshold_km
