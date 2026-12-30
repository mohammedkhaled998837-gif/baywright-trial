"""One mapping and one table row per inbound record and per stock row.

A receipt, the stock it becomes and the candidate putaway offers are the same
half of the warehouse: what came in, and where it sits now.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from baywright.store.putaway import Candidate
from baywright.store.receiving import Receipt, ReceiptLine
from baywright.store.stock import OnHand, StockMove

RECEIPT_HEADERS = ("NUMBER", "SUPPLIER", "STATUS", "EXPECTED", "POSTED")
LINE_HEADERS = ("LINE", "ITEM", "LOT", "QUANTITY", "EXPIRES")
STOCK_HEADERS = ("ITEM", "LOT", "LOCATION", "QUANTITY", "OWNER")
CANDIDATE_HEADERS = ("LOCATION", "COORD", "REMAINING", "HOLDS")


class Named(Protocol):
    """A stored status, which every document header carries."""

    @property
    def value(self) -> str: ...


class Numbered(Protocol):
    """A numbered document header, whatever its other fields are."""

    @property
    def id(self) -> str: ...

    @property
    def number(self) -> str: ...

    @property
    def status(self) -> Named: ...

    @property
    def created_at(self) -> datetime: ...

    @property
    def updated_at(self) -> datetime: ...


def document_dict(record: Numbered) -> dict[str, object]:
    """The fields every numbered document shares, as a JSON-ready mapping.

    A receipt, an order and a count print the same five fields, so they are read
    once here and merged with the fields that belong to each document.
    """
    return {
        "id": record.id,
        "number": record.number,
        "status": record.status.value,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def receipt_dict(receipt: Receipt) -> dict[str, object]:
    """The receipt header as a JSON-ready mapping."""
    return {
        **document_dict(receipt),
        "supplier_id": receipt.supplier_id,
        "customer_id": receipt.customer_id,
        "expected_at": None if receipt.expected_at is None else receipt.expected_at.isoformat(),
        "posted_at": None if receipt.posted_at is None else receipt.posted_at.isoformat(),
        "note": receipt.note,
    }


def receipt_row(receipt: Receipt, *, supplier_label: str | None = None) -> list[str]:
    """The receipt header as one table row, naming the supplier by its code."""
    return [
        receipt.number,
        supplier_label or receipt.supplier_id,
        receipt.status.value,
        "" if receipt.expected_at is None else receipt.expected_at.date().isoformat(),
        "" if receipt.posted_at is None else receipt.posted_at.date().isoformat(),
    ]


def receipt_line_dict(line: ReceiptLine) -> dict[str, object]:
    """One receipt line as a JSON-ready mapping."""
    return {
        "id": line.id,
        "receipt_id": line.receipt_id,
        "line_no": line.line_no,
        "item_id": line.item_id,
        "lot_code": line.lot_code,
        "quantity": line.quantity.format(),
        "expires_at": None if line.expires_at is None else line.expires_at.isoformat(),
    }


def receipt_line_row(line: ReceiptLine, *, item_label: str | None = None) -> list[str]:
    """One receipt line as a table row, naming the item by its SKU."""
    return [
        str(line.line_no),
        item_label or line.item_id,
        line.lot_code or "",
        line.quantity.format(),
        "" if line.expires_at is None else line.expires_at.date().isoformat(),
    ]


def stock_dict(entry: OnHand) -> dict[str, object]:
    """One on-hand row as a JSON-ready mapping."""
    return {
        "item_id": entry.item_id,
        "lot_id": entry.lot_id,
        "location_id": entry.location_id,
        "quantity": entry.quantity.format(),
        "placed": entry.is_placed,
        "owner_id": entry.owner_id,
        "owner": entry.owner or "unassigned",
    }


def stock_row(
    entry: OnHand,
    *,
    item_label: str | None = None,
    lot_label: str | None = None,
    location_label: str | None = None,
) -> list[str]:
    """One on-hand row as a table row, with the codes an operator reads."""
    return [
        item_label or entry.item_id,
        lot_label or "",
        location_label or "not placed",
        entry.quantity.format(),
        entry.owner or "unassigned",
    ]


def move_dict(move: StockMove) -> dict[str, object]:
    """One ledger move as a JSON-ready mapping."""
    return {
        "id": move.id,
        "kind": move.kind.value,
        "item_id": move.item_id,
        "owner_id": move.owner_id,
        "lot_id": move.lot_id,
        "location_id": move.location_id,
        "quantity": move.quantity.format(),
        "occurred_at": move.occurred_at.isoformat(),
        "reference_type": move.reference_type,
        "reference_id": move.reference_id,
    }


def candidate_dict(candidate: Candidate) -> dict[str, object]:
    """One putaway candidate as a JSON-ready mapping."""
    return {
        "location_id": candidate.location.id,
        "code": candidate.location.code,
        "coordinate": candidate.location.coordinate,
        "remaining": candidate.remaining.format(),
        "holds_item": candidate.holds_item,
        "holds_lot": candidate.holds_lot,
    }


def candidate_row(candidate: Candidate) -> list[str]:
    """One putaway candidate as a table row, saying why it was suggested."""
    held = "same lot" if candidate.holds_lot else "same item" if candidate.holds_item else "empty"
    return [
        candidate.location.code,
        candidate.location.coordinate,
        candidate.remaining.format(),
        held,
    ]
