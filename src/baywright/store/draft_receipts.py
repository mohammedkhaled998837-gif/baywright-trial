"""Deliveries that were opened and never posted: stock that never reached the ledger.

A receipt is opened when the paperwork arrives and posted when the goods are checked in. A
draft that stays a draft is a delivery nobody finished: the pallet is somewhere in the
building, the supplier has invoiced for it, and the ledger does not know it exists. The stock
is invisible, so nothing allocates it, and the shortage it causes looks like a picking problem.

This lists the drafts by age, because the useful question is not whether a receipt is a draft
but how long it has been one. A draft opened this morning is somebody's next task; one opened a
fortnight ago is stock the warehouse has lost track of.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import partners, receiving, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class DraftReceipt:
    """One receipt still in draft, with how long it has been open."""

    number: str
    supplier: str
    opened_on: date
    days_open: int
    lines: int


def report(tx: Transaction, *, as_of: date) -> list[DraftReceipt]:
    """Every receipt still in draft, the oldest first."""
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found: list[DraftReceipt] = []
    for receipt in receiving.list_receipts(tx, status=ReceiptStatus.DRAFT, limit=MAX_ROWS):
        opened = day_of(receipt.created_at, offset_hours=offset)
        found.append(
            DraftReceipt(
                number=receipt.number,
                supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
                opened_on=opened,
                days_open=max(0, (as_of - opened).days),
                lines=len(receiving.lines_of(tx, receipt.id)),
            )
        )
    return sorted(found, key=lambda row: (-row.days_open, row.number))
