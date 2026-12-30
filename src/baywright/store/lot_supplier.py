"""
Recording which supplier a lot came from, or clearing it.

A lot with no supplier cannot be traced back: a recall says a delivery was bad and the book
cannot say whose. It happens when stock is entered by hand, when a receipt was written
before the supplier record existed, and when an import wrote lots without a supplier column.
Until now the only fix was to reject the lot and receive it again, which throws away its
movements.

The supplier is validated as a live partner with the supplier role, and an empty one clears
it, which puts the lot back on the list of lots a recall cannot trace.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.spec.enums import PartnerRole
from baywright.store import audit, lots, partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierChange:
    """One change to a lot's supplier: the lot code, the old supplier and the new one."""

    code: str
    before: str
    after: str


def set_supplier(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    lot_id: str,
    supplier_code: str | None,
) -> SupplierChange:
    """Record the supplier a lot came from, or clear it when nobody knows."""
    current = lots.require(tx, lot_id)
    supplier_id = None
    if supplier_code is not None and supplier_code.strip():
        supplier = partners.require_role(
            tx,
            partner_id=partners.require_by_code(tx, supplier_code.strip()).id,
            role=PartnerRole.SUPPLIER,
            purpose="a lot",
        )
        supplier_id = supplier.id
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    support.set_column(
        tx,
        table="lot",
        identifier=current.id,
        column="supplier_id",
        value=supplier_id,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="lot.supplier",
        entity="lot",
        entity_id=current.id,
        detail={
            "code": current.code,
            "before": codes.get(current.supplier_id, "") if current.supplier_id else "",
            "after": supplier_code or "",
        },
    )
    return SupplierChange(
        code=current.code,
        before=codes.get(current.supplier_id, "") if current.supplier_id else "",
        after=supplier_code or "",
    )
