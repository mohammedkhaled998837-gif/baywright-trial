"""What part of the receipts each supplier sends, and how many of them were posted.

A supplier page says what a supplier sent; it does not say what part of the warehouse's arrivals one
supplier is. A book where a third of the trucks come from one dairy is a book that stops when that
dairy does, and the dependency is invisible in a list of receipts that were all posted on time. The
receipts carry the supplier, so the share is arithmetic over rows already on the record.

The share is of the receipts, not of the units, because this is a question about arrivals and the
work each arrival costs. A supplier whose receipts are never posted is shown with its own count of
posted receipts rather than being folded into the share.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.store import partners, receiving
from baywright.store.report_shares import share_of

_share_of = share_of


@dataclass(frozen=True, slots=True)
class SupplierReceipts:
    """One supplier: how many receipts arrived and how many of them were posted."""

    supplier: str
    receipts: int
    posted: int


def by_supplier(tx: Transaction) -> list[tuple[SupplierReceipts, int]]:
    """Each supplier with a receipt, the one who sent most first, with its part of the arrivals."""
    codes = partners.codes_by_id(tx)
    running: dict[str, list[int]] = {}
    for receipt in receiving.list_receipts(tx):
        row = running.setdefault(receipt.supplier_id, [0, 0])
        row[0] += 1
        if receipt.posted_at is not None:
            row[1] += 1
    whole = sum(counts[0] for counts in running.values())
    found = [
        SupplierReceipts(
            supplier=codes.get(supplier_id, supplier_id),
            receipts=counts[0],
            posted=counts[1],
        )
        for supplier_id, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.receipts, row.supplier))
    return [(row, _share_of(row.receipts, whole)) for row in ranked]
