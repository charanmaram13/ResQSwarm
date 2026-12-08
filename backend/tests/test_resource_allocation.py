"""Unit tests for deterministic resource allocation and shortage detection."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.schemas import (
    Coordinates,
    DisasterIntelligenceItem,
    DisasterType,
    ResourceType,
    SeverityLevel,
    Warehouse,
)
from app.optimization.allocator import allocate_resources


def test_allocation_prevents_over_allocation_and_detects_shortage():
    warehouses = {
        "wh-1": Warehouse(
            id="wh-1",
            name="Test Depot 1",
            coordinates=Coordinates(lat=13.0, lng=80.2),
            inventory={
                ResourceType.WATER_LITERS: 1000,
                ResourceType.FOOD_KITS: 200,
                ResourceType.MEDICAL_KITS: 50,
                ResourceType.BLANKETS: 100,
                ResourceType.RESCUE_EQUIPMENT: 10,
            },
        )
    }

    assessments = [
        DisasterIntelligenceItem(
            report_id="REP-1",
            location_name="Zone Alpha",
            coordinates=Coordinates(lat=13.01, lng=80.21),
            disaster_type=DisasterType.FLOOD,
            severity=SeverityLevel.CRITICAL,
            urgency_score=95,
            affected_population=2000,
            estimated_vulnerable_population=500,
            priority_rank=1,
            required_resources={
                ResourceType.WATER_LITERS: 1500,  # Exceeds 1000 available
                ResourceType.FOOD_KITS: 150,
                ResourceType.MEDICAL_KITS: 40,
                ResourceType.BLANKETS: 80,
                ResourceType.RESCUE_EQUIPMENT: 8,
            },
            key_risks=["Flooding"],
            reasoning="Critical flood zone",
        )
    ]

    result = allocate_resources(assessments, warehouses)

    # Zero over-allocation: remaining water must be exactly 0, not negative
    assert result.remaining_inventory["wh-1"][ResourceType.WATER_LITERS] == 0
    assert result.remaining_inventory["wh-1"][ResourceType.FOOD_KITS] == 50
    assert len(result.allocations) == 1
    assert result.allocations[0].allocated[ResourceType.WATER_LITERS] == 1000

    # Shortage accurately recorded for water (1500 - 1000 = 500)
    assert len(result.shortages) == 1
    assert result.shortages[0].resource == ResourceType.WATER_LITERS
    assert result.shortages[0].shortfall_units == 500


def test_priority_order_allocation_across_multiple_zones():
    warehouses = {
        "wh-1": Warehouse(
            id="wh-1",
            name="Central Hub",
            coordinates=Coordinates(lat=13.0, lng=80.2),
            inventory={
                ResourceType.WATER_LITERS: 500,
                ResourceType.FOOD_KITS: 500,
                ResourceType.MEDICAL_KITS: 500,
                ResourceType.BLANKETS: 500,
                ResourceType.RESCUE_EQUIPMENT: 100,
            },
        )
    }

    low_priority = DisasterIntelligenceItem(
        report_id="REP-LOW",
        location_name="Zone Low",
        coordinates=Coordinates(lat=13.01, lng=80.21),
        disaster_type=DisasterType.FLOOD,
        severity=SeverityLevel.MODERATE,
        urgency_score=45,
        affected_population=300,
        estimated_vulnerable_population=40,
        priority_rank=2,
        required_resources={
            ResourceType.WATER_LITERS: 400,
            ResourceType.FOOD_KITS: 100,
            ResourceType.MEDICAL_KITS: 20,
            ResourceType.BLANKETS: 50,
            ResourceType.RESCUE_EQUIPMENT: 5,
        },
        key_risks=["Waterlogging"],
        reasoning="Moderate risk",
    )

    high_priority = DisasterIntelligenceItem(
        report_id="REP-HIGH",
        location_name="Zone Critical",
        coordinates=Coordinates(lat=13.02, lng=80.22),
        disaster_type=DisasterType.FLOOD,
        severity=SeverityLevel.CRITICAL,
        urgency_score=92,
        affected_population=3000,
        estimated_vulnerable_population=800,
        priority_rank=1,
        required_resources={
            ResourceType.WATER_LITERS: 400,
            ResourceType.FOOD_KITS: 100,
            ResourceType.MEDICAL_KITS: 20,
            ResourceType.BLANKETS: 50,
            ResourceType.RESCUE_EQUIPMENT: 5,
        },
        key_risks=["Submerged clinic"],
        reasoning="Highest priority",
    )

    # Pass low priority first to verify allocator sorts by priority_rank
    result = allocate_resources([low_priority, high_priority], warehouses)
    alloc_by_loc = {a.location_id: a for a in result.allocations}

    assert alloc_by_loc["REP-HIGH"].allocated[ResourceType.WATER_LITERS] == 400
    assert alloc_by_loc["REP-LOW"].allocated[ResourceType.WATER_LITERS] == 100
    assert any(s.location_id == "REP-LOW" and s.shortfall_units == 300 for s in result.shortages)
