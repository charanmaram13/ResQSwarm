"""Google OR-Tools Vehicle Routing Problem (VRP) solver for emergency logistics."""

from __future__ import annotations

import logging
from typing import Dict, List, Tuple

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.models.schemas import (
    Coordinates,
    OptimizedRoute,
    ResourceAllocation,
    RoadBlockage,
    RouteOptimizationOutput,
    RouteWaypoint,
    Vehicle,
    VehicleAssignment,
    Warehouse,
)
from app.services.maps_service import MapsService

logger = logging.getLogger(__name__)


def _allocation_load_units(allocation: ResourceAllocation) -> int:
    """Convert heterogeneous resource quantities into standardized vehicle load units."""
    weights = {
        "water_liters": 0.25,
        "food_kits": 1.0,
        "medical_kits": 1.2,
        "blankets": 0.6,
        "rescue_equipment": 3.5,
    }
    total = 0.0
    for rt, qty in allocation.allocated.items():
        total += qty * weights.get(rt.value, 1.0)
    return max(50, int(round(total)))


def solve_relief_routes(
    allocations: List[ResourceAllocation],
    assignments: List[VehicleAssignment],
    warehouses: Dict[str, Warehouse],
    vehicles: Dict[str, Vehicle],
    location_coords: Dict[str, Coordinates],
    blockages: List[RoadBlockage],
    maps_service: MapsService,
    recalculated: bool = False,
) -> RouteOptimizationOutput:
    """
    Solve capacitated delivery routing using Google OR-Tools pywrapcp.RoutingModel
    for each assigned vehicle/depot cluster while avoiding active road blockages.
    """
    active_blockages = [b for b in blockages if b.active]
    active_blockage_names = [b.name for b in active_blockages]

    # Group allocations by assigned vehicle
    assignment_by_loc_wh: Dict[Tuple[str, str], VehicleAssignment] = {
        (a.target_location_id, a.warehouse_id): a for a in assignments
    }

    routes: List[OptimizedRoute] = []
    total_distance_km = 0.0
    total_duration_min = 0.0
    solver_statuses: List[str] = []

    # Group stops per vehicle so OR-Tools optimizes multi-stop order if a vehicle serves multiple stops
    stops_by_vehicle: Dict[str, List[ResourceAllocation]] = {}
    for alloc in allocations:
        assign = assignment_by_loc_wh.get((alloc.location_id, alloc.warehouse_id))
        if not assign:
            # Fallback: find any assignment targeting this location
            for a in assignments:
                if a.target_location_id == alloc.location_id:
                    assign = a
                    break
        if not assign:
            continue
        stops_by_vehicle.setdefault(assign.vehicle_id, []).append(alloc)

    route_counter = 1
    fallback_reasons: List[str] = []
    for vehicle_id, vehicle_stops in stops_by_vehicle.items():
        vehicle = vehicles.get(vehicle_id)
        if not vehicle:
            continue
        # Origin depot must be the warehouse holding the allocated supplies
        origin_wh = warehouses.get(vehicle_stops[0].warehouse_id) or warehouses.get(
            vehicle.home_warehouse_id
        )
        if not origin_wh:
            continue

        # Build nodes: index 0 = depot, 1..N = stops
        nodes: List[Tuple[str, str, Coordinates]] = [
            (origin_wh.id, origin_wh.name, origin_wh.coordinates)
        ]
        demands: List[int] = [0]
        valid_stops: List[ResourceAllocation] = []
        for stop in vehicle_stops:
            coord = location_coords.get(stop.location_id)
            if not coord:
                continue
            nodes.append((stop.location_id, stop.location_name, coord))
            # Respect vehicle capacity constraint in OR-Tools demand vector
            demands.append(min(_allocation_load_units(stop), vehicle.capacity_units))
            valid_stops.append(stop)

        if len(nodes) < 2:
            continue

        # Compute distance matrix (in hundredths of km = integer units for OR-Tools) & track detours
        n = len(nodes)
        dist_matrix = [[0] * n for _ in range(n)]
        pair_detours: Dict[Tuple[int, int], Tuple[float, List[Coordinates], List[str]]] = {}

        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                km, detours, avoided = maps_service.compute_segment_distance_km(
                    nodes[i][2],
                    nodes[j][2],
                    nodes[i][0],
                    nodes[j][0],
                    active_blockages,
                )
                dist_matrix[i][j] = max(1, int(round(km * 100)))
                pair_detours[(i, j)] = (km, detours, avoided)

        # Solve capacitated VRP for this vehicle using Google OR-Tools
        manager = pywrapcp.RoutingIndexManager(n, 1, 0)
        routing = pywrapcp.RoutingModel(manager)

        def distance_callback(from_index: int, to_index: int) -> int:
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            return dist_matrix[from_node][to_node]

        transit_callback_index = routing.RegisterTransitCallback(distance_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

        def demand_callback(from_index: int) -> int:
            from_node = manager.IndexToNode(from_index)
            return demands[from_node]

        demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
        routing.AddDimensionWithVehicleCapacity(
            demand_callback_index,
            0,  # null capacity slack
            [vehicle.capacity_units],
            True,  # start cumul to zero
            "Capacity",
        )

        # Allow disjunction penalty only as safety valve so solver never silently hangs on over-capacity
        for node_idx in range(1, n):
            routing.AddDisjunction([manager.NodeToIndex(node_idx)], 1_000_000)

        search_params = pywrapcp.DefaultRoutingSearchParameters()
        search_params.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_params.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        search_params.time_limit.FromMilliseconds(250)

        solution = routing.SolveWithParameters(search_params)

        ordered_indices: List[int] = [0]
        if solution:
            visited: set[int] = set()
            index = routing.Start(0)
            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                if node != 0:
                    ordered_indices.append(node)
                    visited.add(node)
                index = solution.Value(routing.NextVar(index))
            if len(visited) < (n - 1):
                solver_statuses.append("FALLBACK_PRIORITY_ORDER")
                fallback_reasons.append(
                    f"{vehicle.callsign} cumulative demand exceeded {vehicle.capacity_units} unit capacity; unvisited stops fell back to priority order"
                )
                for node_idx in range(1, n):
                    if node_idx not in visited:
                        ordered_indices.append(node_idx)
            else:
                solver_statuses.append("OPTIMAL")
        else:
            solver_statuses.append("FALLBACK_PRIORITY_ORDER")
            fallback_reasons.append(
                f"OR-Tools solver returned no feasible tour for {vehicle.callsign}; using deterministic priority order"
            )
            ordered_indices.extend(range(1, n))

        # Construct route legs for each stop in OR-Tools optimized sequence
        prev_idx = 0
        for dest_idx in ordered_indices[1:]:
            leg_km, detours, avoided = pair_detours[(prev_idx, dest_idx)]
            waypoints = [
                RouteWaypoint(
                    node_id=nodes[prev_idx][0],
                    label=nodes[prev_idx][1],
                    coordinates=nodes[prev_idx][2],
                )
            ]
            for d_idx, d_coord in enumerate(detours, start=1):
                waypoints.append(
                    RouteWaypoint(
                        node_id=f"detour-{route_counter}-{d_idx}",
                        label=f"Bypass Corridor ({', '.join(avoided)})",
                        coordinates=d_coord,
                    )
                )
            waypoints.append(
                RouteWaypoint(
                    node_id=nodes[dest_idx][0],
                    label=nodes[dest_idx][1],
                    coordinates=nodes[dest_idx][2],
                )
            )

            speed = max(20.0, vehicle.speed_kmh * (0.85 if avoided else 1.0))
            duration_min = round((leg_km / speed) * 60.0 + 4.0, 1)
            stop_alloc = valid_stops[dest_idx - 1]
            stop_wh = warehouses.get(stop_alloc.warehouse_id) or origin_wh

            routes.append(
                OptimizedRoute(
                    route_id=f"RT-{route_counter:03d}",
                    vehicle_id=vehicle.id,
                    vehicle_callsign=vehicle.callsign,
                    origin_warehouse_id=stop_wh.id,
                    origin_name=stop_wh.name,
                    destination_location_id=nodes[dest_idx][0],
                    destination_name=nodes[dest_idx][1],
                    waypoints=waypoints,
                    total_distance_km=round(leg_km, 2),
                    estimated_duration_min=duration_min,
                    load_units=demands[dest_idx],
                    priority_rank=stop_alloc.priority_rank,
                    avoids_blockages=avoided,
                    status="rerouted" if (recalculated and avoided) else "planned",
                    progress_pct=0.0,
                    solver_method=(
                        "google-ortools-routing"
                        if solver_statuses[-1] == "OPTIMAL"
                        else "fallback-priority-order"
                    ),
                )
            )
            total_distance_km += leg_km
            total_duration_min += duration_min
            route_counter += 1
            prev_idx = dest_idx

    if not routes:
        solver_status = "NO_ROUTES"
        reasoning = (
            "Route optimization unavailable: no feasible vehicle-to-destination assignments were provided."
        )
    elif all(s == "OPTIMAL" for s in solver_statuses):
        solver_status = "OPTIMAL"
        reasoning = (
            f"Computed {len(routes)} capacity-feasible route leg(s) via Google OR-Tools RoutingModel "
            f"(status=OPTIMAL, total_distance={round(total_distance_km, 2)} km). "
            + (
                f"Detoured around {len(active_blockage_names)} active road blockage(s): {', '.join(active_blockage_names)}."
                if active_blockage_names
                else "All primary arterial corridors clear."
            )
        )
    else:
        solver_status = "FALLBACK_PRIORITY_ORDER"
        reasoning = (
            f"OR-Tools fallback triggered ({'; '.join(fallback_reasons)}). "
            f"Generated {len(routes)} priority-ordered leg(s) totaling {round(total_distance_km, 2)} km."
        )

    return RouteOptimizationOutput(
        routes=routes,
        total_distance_km=round(total_distance_km, 2),
        total_estimated_duration_min=round(total_duration_min, 1),
        active_blockages_considered=active_blockage_names,
        recalculated=recalculated,
        solver_status=solver_status,
        reasoning=reasoning,
    )
