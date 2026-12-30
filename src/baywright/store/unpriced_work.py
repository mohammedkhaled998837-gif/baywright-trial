"""The work the ledger shows and no handling charge covers.

A handling charge is raised per document, by a pass that reads the receipts and the shipments
of a period. A receipt posted after that pass ran, or a period that was priced before its
documents were posted, leaves work with no charge: the stock is on the shelf, the labour was
spent, and the bill for that period never asked for either. Nothing is wrong on any single
page - the receipt is posted, the period is billed - and the two facts only disagree when
somebody puts them next to each other.

Only documents that finished count. A receipt still in draft has not been posted, so its work
has not happened yet; naming it would be telling an operator to bill for a delivery that is
still on the dock.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import HandlingKind
from baywright.store import handling, partners, receiving, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class UnpricedReceipt:
    """One posted receipt with no handling charge behind it."""

    number: str
    receipt_id: str
    supplier: str
    posted_on: date
    days: int


def receipts(tx: Transaction, *, as_of: date) -> list[UnpricedReceipt]:
    """Every posted receipt no charge covers, the one that has waited longest first."""
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    priced = handling.priced_documents(tx, kind=HandlingKind.RECEIPT)
    found: list[UnpricedReceipt] = []
    for receipt in receiving.list_receipts(tx, limit=MAX_ROWS):
        if receipt.posted_at is None or receipt.id in priced:
            continue
        posted_on = day_of(receipt.posted_at, offset_hours=offset)
        found.append(
            UnpricedReceipt(
                number=receipt.number,
                receipt_id=receipt.id,
                supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
                posted_on=posted_on,
                days=max(0, (as_of - posted_on).days),
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.number))
