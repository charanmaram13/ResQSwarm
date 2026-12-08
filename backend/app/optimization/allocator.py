"""Deterministic resource allocation & shortage detection engine."""

from __future__ import annotations

from copy import deepcopy
from typing import Dict, List

from app.models.schemas import (
    DisasterIntelligenceItem,
    ResourceAllocation,
    ResourcePlanOutput,
    ResourceShortage,
    ResourceType,
    Warehouse,
)
from app.services.maps_service import haversine_km


def allocate_resources(
    assessments: List[DisasterIntelligenceItem],
    warehouses: Dict[str, Warehouse],
) -> ResourcePlanOutput:
    """
    Deterministically match available warehouse inventory to prioritized affected locations.
    Guarantees zero over-allocation across warehouses and reports exact shortages.
    """
    working_inventory: Dict[str, Dict[ResourceType, int]] = {
        wh_id: deepcopy(wh.inventory) for wh_id, wh in warehouses.items()
    }
    ordered_assessments = sorted(assessments, key=lambda a: (a.priority_rank, -a.urgency_score))

    allocations: List[ResourceAllocation] = []
    shortages: List[ResourceShortage] = []
    warnings: List[str] = []
    total_allocated = 0

    for item in ordered_assessments:
        # Rank warehouses by proximity to the affected location
        ranked_wh = sorted(
            warehouses.values(),
            key=lambda wh: haversine_km(wh.coordinates, item.coordinates),
        )
        if not ranked_wh:
            for resource_type, needed_qty in item.required_resources.items():
                if needed_qty > 0:
                    shortages.append(
                        ResourceShortage(
                            location_id=item.report_id,
                            location_name=item.location_name,
                            resource=resource_type,
                            shortfall_units=needed_qty,
                            severity=item.severity,
                        )
                    )
            warnings.append(f"No relief warehouses available for {item.location_name}; emergency resupply needed.")
            continue
        primary_wh = ranked_wh[0]

        remaining_need = dict(item.required_resources)
        allocated_by_wh: Dict[str, Dict[ResourceType, int]] = {wh.id: {} for wh in ranked_wh}

        for resource_type, needed_qty in remaining_need.items():
            if needed_qty <= 0:
                continue
            still_needed = needed_qty
            for wh in ranked_wh:
                available = working_inventory[wh.id].get(resource_type, 0)
                if available <= 0:
                    continue
                take = min(available, still_needed)
                if take > 0:
                    working_inventory[wh.id][resource_type] = available - take
                    allocated_by_wh[wh.id][resource_type] = allocated_by_wh[wh.id].get(resource_type, 0) + take
                    still_needed -= take
                    total_allocated += take
                if still_needed == 0:
                    break

            if still_needed > 0:
                shortages.append(
                    ResourceShortage(
                        location_id=item.report_id,
                        location_name=item.location_name,
                        resource=resource_type,
                        shortfall_units=still_needed,
                        severity=item.severity,
                    )
                )

        # Combine per-warehouse allocations into clean ResourceAllocation entries
        total_requested = sum(item.required_resources.values()) or 1
        location_total_allocated = 0
        for wh in ranked_wh:
            wh_alloc = allocated_by_wh[wh.id]
            if not wh_alloc:
                continue
            wh_sum = sum(wh_alloc.values())
            location_total_allocated += wh_sum
            # Fill zero entries for schema consistency
            normalized_alloc = {rt: wh_alloc.get(rt, 0) for rt in ResourceType}
            allocations.append(
                ResourceAllocation(
                    location_id=item.report_id,
                    location_name=item.location_name,
                    warehouse_id=wh.id,
                    warehouse_name=wh.name,
                    allocated=normalized_alloc,
                    requested=item.required_resources,
                    fulfillment_pct=round((wh_sum / total_requested) * 100.0, 1),
                    priority_rank=item.priority_rank,
                )
            )

        if location_total_allocated == 0:
            warnings.append(f"No inventory available for {item.location_name}; emergency resupply needed.")
        elif location_total_allocated < total_requested:
            pct = round((location_total_allocated / total_requested) * 100.0, 1)
            warnings.append(
                f"{item.location_name} fulfilled at {pct}% ({primary_wh.name} supplemented by regional depots)."
            )

    reasoning = (
        f"Allocated {total_allocated} total relief units across {len(ordered_assessments)} prioritized "
        f"locations using proximity-weighted deterministic inventory reservation. "
        f"Detected {len(shortages)} resource shortfall line-items with strict zero-over-allocation guards."
    )

    return ResourcePlanOutput(
        allocations=allocations,
        shortages=shortages,
        remaining_inventory=working_inventory,
        total_units_allocated=total_allocated,
        warnings=warnings,
        reasoning=reasoning,
    )
