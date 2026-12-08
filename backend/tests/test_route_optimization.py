"""Unit tests for Google OR-Tools VRP route solver and road blockage rerouting."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.schemas import (
    Coordinates,
    ResourceAllocation,
    ResourceType,
    RoadBlockage,
    Vehicle,
    VehicleAssignment,
    VehicleType,
    Warehouse,
)
from app.optimization.vrp_solver import solve_relief_routes
from app.services.maps_service import MapsService


def test_ortools_solver_computes_routes_and_detours_around_blockage():
    wh = Warehouse(
        id="wh-central",
        name="Central Relief Depot",
        coordinates=Coordinates(lat=13.0067, lng=80.2206),
        inventory={rt: 1000 for rt in ResourceType},
    )
    veh = Vehicle(
        id="veh-01",
        callsign="RESQ-AMP-01",
        vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
        capacity_units=4000,
        current_coordinates=wh.coordinates,
        home_warehouse_id="wh-central",
    )
    alloc = ResourceAllocation(
        location_id="REP-1",
        location_name="Velachery Basin",
        warehouse_id="wh-central",
        warehouse_name=wh.name,
        allocated={
            ResourceType.WATER_LITERS: 1000,
            ResourceType.FOOD_KITS: 200,
            ResourceType.MEDICAL_KITS: 50,
            ResourceType.BLANKETS: 150,
            ResourceType.RESCUE_EQUIPMENT: 20,
        },
        requested={rt: 1000 for rt in ResourceType},
        fulfillment_pct=100.0,
        priority_rank=1,
    )
    assign = VehicleAssignment(
        vehicle_id="veh-01",
        callsign="RESQ-AMP-01",
        vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
        warehouse_id="wh-central",
        target_location_id="REP-1",
        target_location_name="Velachery Basin",
        assigned_load_units=700,
        capacity_units=4000,
        utilization_pct=17.5,
    )
    loc_coords = {"REP-1": Coordinates(lat=12.9815, lng=80.2180)}
    maps = MapsService()

    # Clear corridor baseline
    baseline = solve_relief_routes(
        allocations=[alloc],
        assignments=[assign],
        warehouses={"wh-central": wh},
        vehicles={"veh-01": veh},
        location_coords=loc_coords,
        blockages=[],
        maps_service=maps,
        recalculated=False,
    )
    assert baseline.solver_status == "OPTIMAL"
    assert len(baseline.routes) == 1
    assert baseline.routes[0].avoids_blockages == []
    assert len(baseline.routes[0].waypoints) == 2

    # With simulated road blockage
    blockage = RoadBlockage(
        id="BLK-1",
        name="Guindy-Velachery Bridge",
        from_node="wh-central",
        to_node="REP-1",
        coordinates=Coordinates(lat=12.9942, lng=80.2194),
        reason="Submerged bridge",
        active=True,
    )
    rerouted = solve_relief_routes(
        allocations=[alloc],
        assignments=[assign],
        warehouses={"wh-central": wh},
        vehicles={"veh-01": veh},
        location_coords=loc_coords,
        blockages=[blockage],
        maps_service=maps,
        recalculated=True,
    )
    assert rerouted.recalculated is True
    assert len(rerouted.routes) == 1
    assert "Guindy-Velachery Bridge" in rerouted.routes[0].avoids_blockages
    assert len(rerouted.routes[0].waypoints) == 3  # includes bypass waypoint
    assert rerouted.total_distance_km > baseline.total_distance_km


def test_ortools_reports_no_routes_and_capacity_fallback_honestly():
    wh = Warehouse(
        id="wh-central",
        name="Central Relief Depot",
        coordinates=Coordinates(lat=13.0067, lng=80.2206),
        inventory={rt: 1000 for rt in ResourceType},
    )
    maps = MapsService()

    empty_result = solve_relief_routes(
        allocations=[],
        assignments=[],
        warehouses={"wh-central": wh},
        vehicles={},
        location_coords={},
        blockages=[],
        maps_service=maps,
    )
    assert empty_result.solver_status == "NO_ROUTES"
    assert "unavailable" in empty_result.reasoning.lower()

    # Single vehicle serving 2 stops whose combined demand exceeds capacity -> OR-Tools drops 2nd stop & triggers honest fallback
    veh = Vehicle(
        id="veh-small",
        callsign="RESQ-MINI",
        vehicle_type=VehicleType.UTILITY_4X4,
        capacity_units=300,
        current_coordinates=wh.coordinates,
        home_warehouse_id="wh-central",
    )
    alloc1 = ResourceAllocation(
        location_id="REP-A",
        location_name="Zone A",
        warehouse_id="wh-central",
        warehouse_name=wh.name,
        allocated={rt: 250 for rt in ResourceType},
        requested={rt: 250 for rt in ResourceType},
        fulfillment_pct=100.0,
        priority_rank=1,
    )
    alloc2 = ResourceAllocation(
        location_id="REP-B",
        location_name="Zone B",
        warehouse_id="wh-central",
        warehouse_name=wh.name,
        allocated={rt: 250 for rt in ResourceType},
        requested={rt: 250 for rt in ResourceType},
        fulfillment_pct=100.0,
        priority_rank=2,
    )
    assign_a = VehicleAssignment(
        vehicle_id="veh-small",
        callsign="RESQ-MINI",
        vehicle_type=VehicleType.UTILITY_4X4,
        warehouse_id="wh-central",
        target_location_id="REP-A",
        target_location_name="Zone A",
        assigned_load_units=300,
        capacity_units=300,
        utilization_pct=100.0,
    )
    assign_b = VehicleAssignment(
        vehicle_id="veh-small",
        callsign="RESQ-MINI",
        vehicle_type=VehicleType.UTILITY_4X4,
        warehouse_id="wh-central",
        target_location_id="REP-B",
        target_location_name="Zone B",
        assigned_load_units=300,
        capacity_units=300,
        utilization_pct=100.0,
    )
    cap_fallback = solve_relief_routes(
        allocations=[alloc1, alloc2],
        assignments=[assign_a, assign_b],
        warehouses={"wh-central": wh},
        vehicles={"veh-small": veh},
        location_coords={
            "REP-A": Coordinates(lat=13.02, lng=80.23),
            "REP-B": Coordinates(lat=12.97, lng=80.19),
        },
        blockages=[],
        maps_service=maps,
    )
    assert cap_fallback.solver_status == "FALLBACK_PRIORITY_ORDER"
    assert "fallback" in cap_fallback.reasoning.lower()
