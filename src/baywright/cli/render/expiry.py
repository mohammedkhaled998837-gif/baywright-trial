"""Rendering the expiry report: one row per lot, soonest first.

Kept apart from the general record renderers because the report is the one place
that shows a date beside the number of days left, and a reader compares those two
columns before anything else.
"""

from __future__ import annotations

from baywright.quantity import Quantity
from baywright.store.expiry import ExpiringStock

EXPIRY_HEADERS = ("EXPIRES", "DAYS LEFT", "ITEM", "LOT", "STATUS", "LOCATION", "QUANTITY")


def expiry_dict(entry: ExpiringStock) -> dict[str, object]:
    """One expiring lot as a JSON-ready mapping."""
    return {
        "item_id": entry.item_id,
        "sku": entry.item_sku,
        "lot_id": entry.lot_id,
        "lot": entry.lot_code,
        "location_id": entry.location_id,
        "location": entry.location_code,
        "quantity": entry.quantity.format(),
        "expires_at": entry.expires_at.date().isoformat(),
        "days_left": entry.days_left,
        "lot_status": None if entry.lot_status is None else entry.lot_status.value,
        "expired": entry.is_expired,
    }


def expiry_row(entry: ExpiringStock) -> list[str]:
    """One expiring lot as a table row, with the days left beside the date."""
    return [
        entry.expires_at.date().isoformat(),
        str(entry.days_left),
        entry.item_sku,
        entry.lot_code or "",
        "no lot" if entry.lot_status is None else entry.lot_status.value,
        entry.location_code or "not placed",
        Quantity(entry.quantity.milli).format(),
    ]
