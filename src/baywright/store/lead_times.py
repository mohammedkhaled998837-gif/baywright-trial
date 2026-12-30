"""How long the paperwork takes: from the delivery arriving to it being posted.

A receipt is opened when the paperwork arrives and posted when the goods are checked in. The gap
between those two days is the warehouse's own delay, and it is the one number that explains why
stock that arrived on Monday cannot be picked on Tuesday. It is also invisible: both days are on
the record, and nothing compares them.

The lead time is measured per supplier, because the delay usually belongs to the paperwork that
came with the delivery as much as to the people checking it. Receipts still in draft are left
out: they have not finished, and counting them as slow would punish a delivery that arrived an
hour ago.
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
class ReceiptLead:
    """One posted receipt and how long it took to post."""

    number: str
    supplier: str
    opened_on: date
    posted_on: date

    @property
    def days(self) -> int:
        """How many whole days the delivery waited between the two records."""
        return max(0, (self.posted_on - self.opened_on).days)


@dataclass(frozen=True, slots=True)
class SupplierLead:
    """One supplier's receipts and the average wait they take."""

    supplier: str
    receipts: int
    days: int
    worst_days: int


def receipts(tx: Transaction) -> list[ReceiptLead]:
    """Every posted receipt, with the two days that bound it."""
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found: list[ReceiptLead] = []
    for receipt in receiving.list_receipts(tx, status=ReceiptStatus.POSTED, limit=MAX_ROWS):
        if receipt.posted_at is None:
            continue
        found.append(
            ReceiptLead(
                number=receipt.number,
                supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
                opened_on=day_of(receipt.created_at, offset_hours=offset),
                posted_on=day_of(receipt.posted_at, offset_hours=offset),
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.number))


def by_supplier(tx: Transaction) -> list[SupplierLead]:
    """Every supplier's receipts, the slowest first."""
    per_supplier: dict[str, list[int]] = {}
    for row in receipts(tx):
        per_supplier.setdefault(row.supplier, []).append(row.days)
    return sorted(
        [
            SupplierLead(
                supplier=supplier,
                receipts=len(days),
                days=sum(days) // len(days),
                worst_days=max(days),
            )
            for supplier, days in per_supplier.items()
        ],
        key=lambda entry: (-entry.days, entry.supplier),
    )
