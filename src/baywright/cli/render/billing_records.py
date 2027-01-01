"""One mapping and one table row per tariff and per charge.

Storage and handling are priced by dated tariffs, and the charges they issue
are what an invoice collects.
"""

from __future__ import annotations

from baywright.quantity import Quantity
from baywright.store.billing import StorageCharge, StorageRate
from baywright.store.tiers import RateTier

RATE_HEADERS = ("KIND", "PER UNIT/DAY", "CURRENCY", "FROM", "STATUS")
CHARGE_HEADERS = ("PERIOD", "LOCATION", "ITEM", "LOT", "QTY-DAYS", "RATE", "AMOUNT", "OWNER", "ID")


def rate_dict(rate: StorageRate) -> dict[str, object]:
    """One storage tariff as a JSON-ready mapping."""
    return {
        "id": rate.id,
        "location_kind": rate.location_kind.value,
        "cents_per_unit_day": rate.cents_per_unit_day,
        "currency": rate.currency,
        "effective_from": rate.effective_from.isoformat(),
        "status": rate.status.value,
    }


def tier_dict(tier: RateTier) -> dict[str, object]:
    """One block of a tiered storage tariff as a JSON-ready mapping."""
    return {
        "id": tier.id,
        "rate_id": tier.rate_id,
        "up_to": None if tier.up_to_milli is None else Quantity(tier.up_to_milli).format(),
        "cents_per_unit_day": tier.cents_per_unit_day,
    }


def rate_row(rate: StorageRate) -> list[str]:
    """One storage tariff as a table row, priced per unit per day."""
    return [
        rate.location_kind.value,
        f"{rate.cents_per_unit_day / 100:.2f}",
        rate.currency,
        rate.effective_from.isoformat(),
        rate.status.value,
    ]


def charge_dict(charge: StorageCharge) -> dict[str, object]:
    """One issued storage charge as a JSON-ready mapping."""
    return {
        "id": charge.id,
        "period_start": charge.period_start.isoformat(),
        "period_end": charge.period_end.isoformat(),
        "days": charge.days,
        "segment_start": (charge.segment_start or charge.period_start).isoformat(),
        "segment_end": (charge.segment_end or charge.period_end).isoformat(),
        "location_id": charge.location_id,
        "item_id": charge.item_id,
        "lot_id": charge.lot_id,
        "owner_id": charge.owner_id,
        "owner": charge.owner or "unassigned",
        "quantity_days": Quantity(charge.quantity_days_milli).format(),
        "cents_per_unit_day": charge.cents_per_unit_day,
        "currency": charge.currency,
        "amount": charge.amount.format(),
    }


def charge_row(
    charge: StorageCharge,
    *,
    item_label: str | None = None,
    lot_label: str | None = None,
    location_label: str | None = None,
) -> list[str]:
    """One storage charge as a table row, with the codes an operator reads."""
    return [
        (
            f"{charge.segment_start or charge.period_start} to "
            f"{charge.segment_end or charge.period_end}"
        ),
        location_label or charge.location_id,
        item_label or charge.item_id,
        lot_label or "",
        Quantity(charge.quantity_days_milli).format(),
        f"{charge.cents_per_unit_day / 100:.2f}",
        charge.amount.format(),
        charge.owner or "unassigned",
        charge.id,
    ]
