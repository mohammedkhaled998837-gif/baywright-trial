"""Receipts: the document that brings stock into the warehouse.

A receipt is created as a draft, given lines, and then posted. Draft lines can
still be corrected; posting is the point of no return, and it is the only thing
that writes stock into the ledger. Every posted line becomes one receipt move,
so the document and the ledger can never tell different stories: the moves name
the receipt they came from.

Posting also settles the lot. A line that names a lot code either joins the lot
the item already has under that code or creates it, which is what makes a
delivery split across two receipts land in one lot instead of two.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, optional_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import LotStatus, MoveKind, PartnerRole, ReceiptStatus
from baywright.spec.lot import LotSpec
from baywright.spec.receipt import ReceiptLineSpec, ReceiptSpec
from baywright.store import items as item_store
from baywright.store import lots as lot_store
from baywright.store import partners, records, stock, support

RECEIPT_PREFIX: Final[str] = "rcp"
LINE_PREFIX: Final[str] = "rcl"
REFERENCE: Final[str] = "receipt"


@dataclass(frozen=True, slots=True)
class Receipt:
    """A stored receipt header."""

    id: str
    number: str
    supplier_id: str
    customer_id: str | None
    status: ReceiptStatus
    expected_at: datetime | None
    posted_at: datetime | None
    note: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def is_open(self) -> bool:
        """Whether lines can still be added to this receipt."""
        return self.status is ReceiptStatus.DRAFT


@dataclass(frozen=True, slots=True)
class ReceiptLine:
    """One line of a receipt: an item, an optional lot and a quantity."""

    id: str
    receipt_id: str
    line_no: int
    item_id: str
    lot_code: str | None
    expires_at: datetime | None
    quantity: Quantity


def _to_receipt(row: sqlite3.Row) -> Receipt:
    return Receipt(
        id=str(row["id"]),
        number=str(row["number"]),
        supplier_id=str(row["supplier_id"]),
        customer_id=support.text_or_none(row["customer_id"]),
        status=ReceiptStatus(str(row["status"])),
        expected_at=support.stamp_or_none(row["expected_at"]),
        posted_at=support.stamp_or_none(row["posted_at"]),
        note=support.text_or_none(row["note"]),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def _to_line(row: sqlite3.Row) -> ReceiptLine:
    return ReceiptLine(
        id=str(row["id"]),
        receipt_id=str(row["receipt_id"]),
        line_no=int(row["line_no"]),
        item_id=str(row["item_id"]),
        lot_code=support.text_or_none(row["lot_code"]),
        expires_at=support.stamp_or_none(row["expires_at"]),
        quantity=Quantity(int(row["quantity_milli"])),
    )


_RECORDS = records.CodeStore(
    table="receipt", entity="receipt", mapper=_to_receipt, code_column="number"
)
_LINES = records.DocumentStore(
    line_table="receipt_line",
    parent_column="receipt_id",
    entity="receipt line",
    line_mapper=_to_line,
)


def create(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: ReceiptSpec
) -> Receipt:
    """Open a draft receipt for a supplier, refusing a number already used."""
    partners.require_role(
        tx, partner_id=spec.supplier_id, role=PartnerRole.SUPPLIER, purpose="a receipt"
    )
    if spec.customer_id is not None:
        partners.require_role(
            tx, partner_id=spec.customer_id, role=PartnerRole.CUSTOMER, purpose="stock ownership"
        )
    return _RECORDS.create_unique(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        code=spec.number,
        prefix=RECEIPT_PREFIX,
        values={
            "number": spec.number,
            "supplier_id": spec.supplier_id,
            "customer_id": spec.customer_id,
            "status": ReceiptStatus.DRAFT.value,
            "expected_at": optional_text(spec.expected_at),
            "posted_at": None,
            "note": spec.note,
        },
        detail={
            "number": spec.number,
            "supplier_id": spec.supplier_id,
            "customer_id": spec.customer_id,
        },
    )


def get(tx: Transaction, receipt_id: str) -> Receipt | None:
    """The receipt with this identifier, or ``None``."""
    return _RECORDS.get(tx, receipt_id)


def require(tx: Transaction, receipt_id: str) -> Receipt:
    """The receipt with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, receipt_id)


def find_by_number(tx: Transaction, number: str) -> Receipt | None:
    """The receipt with this supplier number, or ``None``."""
    return _RECORDS.find_by_code(tx, number)


def require_by_number(tx: Transaction, number: str) -> Receipt:
    """The receipt with this number, or a typed not-found error."""
    found = find_by_number(tx, number)
    if found is None:
        raise ConflictError("no receipt has that number", number=number)
    return found


def list_receipts(
    tx: Transaction,
    *,
    status: ReceiptStatus | None = None,
    supplier_id: str | None = None,
    limit: int | None = None,
) -> list[Receipt]:
    """Receipts newest first, optionally narrowed to a status or a supplier."""
    return _RECORDS.page(
        tx,
        filters=[("status", support.enum_value(status)), ("supplier_id", supplier_id)],
        order_by="created_at DESC, number",
        limit=limit,
    )


def add_line(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    receipt_id: str,
    item_sku: str,
    quantity_milli: int,
    lot_code: str | None = None,
    expires_at: datetime | None = None,
) -> ReceiptLine:
    """Add one line to a draft receipt, numbered after the lines already there.

    The line names the item by its SKU, the way a delivery note does, and the
    store resolves it: a caller that had to look the item up first would repeat
    the same lookup in every command that takes a line.
    """
    spec = validate_spec(
        ReceiptLineSpec,
        item_id=item_store.require_by_sku(tx, item_sku).id,
        quantity_milli=quantity_milli,
        lot_code=lot_code,
        expires_at=expires_at,
    )
    receipt = require(tx, receipt_id)
    if not receipt.is_open:
        raise ConflictError(
            "only a draft receipt takes new lines",
            status=receipt.status.value,
            receipt_id=receipt_id,
        )
    item = item_store.require(tx, spec.item_id)
    if item.shelf_life_days is not None and spec.expires_at is None:
        raise ConflictError(
            "an item with a shelf life needs an expiry date on the line",
            item_id=item.id,
            sku=item.sku,
        )
    if spec.expires_at is not None and spec.expires_at.date() <= receipt.created_at.date():
        # The lot a posted line creates must expire after the day it arrives, which is the
        # rule the lot itself enforces. Refusing it here says so while the line is still
        # being typed, instead of at posting, when the delivery note is already on file.
        raise ConflictError(
            "a line cannot expire on or before the receipt day",
            number=receipt.number,
            expires_on=spec.expires_at.date().isoformat(),
            received_on=receipt.created_at.date().isoformat(),
        )
    return _LINES.add_line(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        header_id=receipt_id,
        prefix=LINE_PREFIX,
        values={
            "receipt_id": receipt_id,
            "item_id": item.id,
            "lot_code": spec.lot_code,
            "expires_at": optional_text(spec.expires_at),
            "quantity_milli": spec.quantity_milli,
        },
        detail={
            "receipt_id": receipt_id,
            "item_id": item.id,
            "quantity": Quantity(spec.quantity_milli).format(),
        },
    )


def require_line(tx: Transaction, line_id: str) -> ReceiptLine:
    """The line with this identifier, or a typed not-found error."""
    return _LINES.require_line(tx, line_id)


# One reader for numbered lines, re-exported under the name callers use.
lines_of = _LINES.lines_of


def cancel(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, receipt_id: str
) -> Receipt:
    """Cancel a draft receipt that will never be posted.

    A delivery document opened by mistake, or opened for a delivery that never came, has
    to be closed: leaving it as a draft makes the list of work a lie, and deleting it
    would free the number for a different delivery - which is exactly what a receipt
    number must never mean. A posted receipt cannot be cancelled, because its stock is
    already in the ledger; that is corrected by a count or a transfer, not by pretending
    the delivery never happened.
    """
    receipt = require(tx, receipt_id)
    if receipt.status is not ReceiptStatus.DRAFT:
        raise ConflictError(
            "only a draft receipt can be cancelled",
            status=receipt.status.value,
            receipt_id=receipt_id,
        )
    return _RECORDS.transition(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        record=receipt,
        status=ReceiptStatus.CANCELLED,
        action="cancel",
        detail={"number": receipt.number, "lines": len(lines_of(tx, receipt_id))},
    )


def post(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, receipt_id: str) -> Receipt:
    """Post a draft receipt: create or join its lots and write the stock moves."""
    receipt = require(tx, receipt_id)
    if receipt.status is not ReceiptStatus.DRAFT:
        raise ConflictError(
            "only a draft receipt can be posted",
            status=receipt.status.value,
            receipt_id=receipt_id,
        )
    lines = lines_of(tx, receipt_id)
    if not lines:
        raise ConflictError("a receipt needs at least one line", receipt_id=receipt_id)
    for line in lines:
        lot = _lot_for_line(tx, ids=ids, clock=clock, actor=actor, receipt=receipt, line=line)
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            request=stock.MoveRequest(
                kind=MoveKind.RECEIPT,
                item_id=line.item_id,
                quantity=line.quantity,
                reference_type=REFERENCE,
                reference_id=receipt.id,
                owner_id=receipt.customer_id,
                lot_id=None if lot is None else lot.id,
                note=f"receipt {receipt.number} line {line.line_no}",
            ),
        )
    return _RECORDS.transition(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        record=receipt,
        status=ReceiptStatus.POSTED,
        action="post",
        extra={"posted_at": to_text(clock.now())},
        detail={"number": receipt.number, "lines": len(lines)},
    )


def _lot_for_line(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    receipt: Receipt,
    line: ReceiptLine,
) -> lot_store.Lot | None:
    """The lot this line lands in, creating it when the receipt names a new one."""
    if line.lot_code is None:
        return None
    existing = lot_store.find_by_item_and_code(tx, item_id=line.item_id, code=line.lot_code)
    if existing is not None:
        if existing.status is not LotStatus.AVAILABLE:
            raise ConflictError(
                "a lot on hold or rejected cannot receive stock",
                lot_id=existing.id,
                status=existing.status.value,
            )
        return existing
    spec = validate_spec(
        LotSpec,
        code=line.lot_code,
        item_id=line.item_id,
        supplier_id=receipt.supplier_id,
        received_at=clock.now(),
        expires_at=line.expires_at,
    )
    return lot_store.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
