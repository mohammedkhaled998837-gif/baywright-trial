"""
Correcting which partner a draft document belongs to.

A receipt written against the wrong supplier, an order taken for the wrong customer: both
happen when two accounts have similar names, and both were unfixable. The document had to be
cancelled and rewritten, which loses its lines, its note and the work already done against
it.

Only a draft takes a new partner. A posted receipt has already moved stock under a
supplier's name and a shipped order has already gone to a customer, so changing either would
rewrite what happened rather than correct what was entered.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.spec.enums import PartnerRole
from baywright.store import audit, orders, partners, receiving, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class PartnerChange:
    """One change to a document's partner: the document, the field and the new code."""

    number: str
    field: str
    after: str


def set_receipt_supplier(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    receipt_id: str,
    supplier_code: str,
) -> PartnerChange:
    """Record the supplier a draft receipt came from."""
    current = receiving.require(tx, receipt_id)
    if current.posted_at is not None:
        raise ConflictError(
            "a posted receipt already moved stock under that supplier",
            number=current.number,
        )
    supplier = partners.require_role(
        tx,
        partner_id=partners.require_by_code(tx, supplier_code).id,
        role=PartnerRole.SUPPLIER,
        purpose="a receipt",
    )
    support.set_column(
        tx,
        table="receipt",
        identifier=current.id,
        column="supplier_id",
        value=supplier.id,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="receipt.supplier",
        entity="receipt",
        entity_id=current.id,
        detail={"number": current.number, "after": supplier.code},
    )
    return PartnerChange(number=current.number, field="supplier", after=supplier.code)


def set_order_customer(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    customer_code: str,
) -> PartnerChange:
    """Record the customer a draft order is for."""
    current = orders.require(tx, order_id)
    if not current.is_open:
        raise ConflictError(
            "only a draft order takes a new customer",
            number=current.number,
            status=current.status.value,
        )
    customer = partners.require_role(
        tx,
        partner_id=partners.require_by_code(tx, customer_code).id,
        role=PartnerRole.CUSTOMER,
        purpose="an order",
    )
    support.set_column(
        tx,
        table="outbound_order",
        identifier=current.id,
        column="customer_id",
        value=customer.id,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="order.customer",
        entity="order",
        entity_id=current.id,
        detail={"number": current.number, "after": customer.code},
    )
    return PartnerChange(number=current.number, field="customer", after=customer.code)
