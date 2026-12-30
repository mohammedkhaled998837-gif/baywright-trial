"""
Which suppliers' deliveries keep being cancelled.

A receipt is cancelled when the delivery was written up and then never came, or came wrong
enough that the paperwork was closed instead of posted. Either way the bay was planned for a
pallet that did not arrive, and a supplier whose receipts keep being cancelled is a supplier
whose dates cannot be planned on.

The share is counted in receipts, so a cancelled delivery counts the same whatever it
weighed, and only suppliers with at least one cancellation are listed, the worst share
first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import partners, receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierCancels:
    """One supplier: how many receipts were written and how many were cancelled."""

    supplier: str
    receipts: int
    cancelled: int

    @property
    def share(self) -> int:
        """The cancelled share as whole percent of the receipts written."""
        return (self.cancelled * 100) // self.receipts


@dataclass(frozen=True, slots=True)
class ReceiptCancelShare:
    """Every supplier whose receipts were cancelled, the worst share first."""

    rows: list[SupplierCancels]

    @property
    def receipts(self) -> int:
        """How many receipts the listed suppliers were sent."""
        return sum(row.receipts for row in self.rows)

    @property
    def cancelled(self) -> int:
        """How many of them were cancelled."""
        return sum(row.cancelled for row in self.rows)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ReceiptCancelShare:
    """Add the cancelled receipts up by the supplier that sent them."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    counted: dict[str, list[int]] = {}
    for receipt in receiving.list_receipts(tx, limit=limit):
        supplier = codes.get(receipt.supplier_id, receipt.supplier_id)
        bucket = counted.setdefault(supplier, [0, 0])
        bucket[0] += 1
        if receipt.status is ReceiptStatus.CANCELLED:
            bucket[1] += 1
    rows = [
        SupplierCancels(supplier=supplier, receipts=written, cancelled=cancelled)
        for supplier, (written, cancelled) in counted.items()
        if cancelled > 0
    ]
    rows.sort(key=lambda row: (-row.share, -row.cancelled, row.supplier))
    return ReceiptCancelShare(rows=rows)
