"""One mapping and one table row per master-data record.

An item, a location, a partner and a lot are what everything else refers to,
so their two renderings live together, away from the records that move stock.
"""

from __future__ import annotations

from baywright.store.items import Item
from baywright.store.locations import Location
from baywright.store.lots import Lot
from baywright.store.partners import Partner

ITEM_HEADERS = ("SKU", "NAME", "UOM", "STORAGE", "HANDLING", "STATUS")
LOCATION_HEADERS = ("CODE", "COORD", "KIND", "CAPACITY", "MAX LOTS", "STATUS")
PARTNER_HEADERS = ("CODE", "NAME", "ROLES", "EMAIL", "STATUS")
LOT_HEADERS = ("CODE", "ITEM", "SUPPLIER", "RECEIVED", "EXPIRES", "STATUS")


def item_dict(item: Item) -> dict[str, object]:
    """The item as a JSON-ready mapping."""
    return {
        "id": item.id,
        "sku": item.sku,
        "name": item.name,
        "uom": item.uom.value,
        "handling_class": item.handling_class.value,
        "storage_requirement": item.storage_requirement.value,
        "weight_grams": item.weight_grams,
        "units_per_case": item.units_per_case,
        "shelf_life_days": item.shelf_life_days,
        "reorder_point": None if item.reorder_point is None else item.reorder_point.format(),
        "status": item.status.value,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def item_row(item: Item) -> list[str]:
    """The item as one table row."""
    return [
        item.sku,
        item.name,
        item.uom.value,
        item.storage_requirement.value,
        item.handling_class.value,
        item.status.value,
    ]


def location_dict(location: Location) -> dict[str, object]:
    """The location as a JSON-ready mapping."""
    return {
        "id": location.id,
        "code": location.code,
        "kind": location.kind.value,
        "aisle": location.aisle,
        "bay": location.bay,
        "level": location.level,
        "coordinate": location.coordinate,
        "capacity": location.capacity.format(),
        "max_lots": location.max_lots,
        "allow_mixed_items": location.allow_mixed_items,
        "allow_mixed_lots": location.allow_mixed_lots,
        "storage_requirement": (
            None if location.storage_requirement is None else location.storage_requirement.value
        ),
        "status": location.status.value,
        "created_at": location.created_at.isoformat(),
        "updated_at": location.updated_at.isoformat(),
    }


def location_row(location: Location) -> list[str]:
    """The location as one table row."""
    return [
        location.code,
        location.coordinate,
        location.kind.value,
        location.capacity.format(),
        str(location.max_lots),
        location.status.value,
    ]


def partner_dict(partner: Partner) -> dict[str, object]:
    """The partner as a JSON-ready mapping."""
    return {
        "id": partner.id,
        "code": partner.code,
        "name": partner.name,
        "roles": [role.value for role in partner.roles],
        "email": partner.email,
        "phone": partner.phone,
        "status": partner.status.value,
        "payment_terms_days": partner.payment_terms_days,
        "credit_limit": None if partner.credit_limit is None else partner.credit_limit.format(),
        "late_fee_rate": (
            None
            if partner.late_fee_basis_points is None
            else f"{partner.late_fee_basis_points / 100:.2f}"
        ),
        "late_fee_grace_days": partner.late_fee_grace_days,
        "credit_hold_at": (
            None if partner.credit_hold_at is None else partner.credit_hold_at.isoformat()
        ),
        "credit_hold_reason": partner.credit_hold_reason,
        "credit_hold_review_on": (
            None
            if partner.credit_hold_review_on is None
            else partner.credit_hold_review_on.isoformat()
        ),
        "created_at": partner.created_at.isoformat(),
        "updated_at": partner.updated_at.isoformat(),
    }


def partner_row(partner: Partner) -> list[str]:
    """The partner as one table row."""
    return [
        partner.code,
        partner.name,
        ",".join(role.value for role in partner.roles),
        partner.email or "",
        partner.status.value,
    ]


def lot_dict(lot: Lot) -> dict[str, object]:
    """The lot as a JSON-ready mapping."""
    return {
        "id": lot.id,
        "code": lot.code,
        "item_id": lot.item_id,
        "supplier_id": lot.supplier_id,
        "received_at": lot.received_at.isoformat(),
        "expires_at": None if lot.expires_at is None else lot.expires_at.isoformat(),
        "status": lot.status.value,
        "hold_at": None if lot.hold_at is None else lot.hold_at.isoformat(),
        "hold_reason": lot.hold_reason,
        "created_at": lot.created_at.isoformat(),
        "updated_at": lot.updated_at.isoformat(),
    }


def lot_row(
    lot: Lot, *, item_label: str | None = None, supplier_label: str | None = None
) -> list[str]:
    """The lot as one table row.

    A listing shows the SKU and the supplier code rather than internal
    identifiers, because that is what an operator reads off a delivery note.
    """
    return [
        lot.code,
        item_label or lot.item_id,
        supplier_label or lot.supplier_id or "",
        lot.received_at.date().isoformat(),
        "" if lot.expires_at is None else lot.expires_at.date().isoformat(),
        lot.status.value,
    ]
