"""What each supplier's deliveries cost the warehouse to handle.

A receiving charge is priced per unit on the document, and the supplier's name is on the document,
so the money each supplier's deliveries generate is on the record twice over and nothing adds it
up. That number is the warehouse's own price list read from the other side: a supplier whose
deliveries arrive in many small lots costs more to receive per unit than one that sends the same
volume in a few, and the difference is the handling rate meeting a packing habit.

Only receiving charges are counted. A shipment belongs to a customer, not a supplier, and folding
the two together would price a supplier for work somebody else's order caused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.spec.enums import HandlingKind
from baywright.store import handling, receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierYield:
    """One supplier's receiving charges: how many documents, how much on them, what each cost."""

    supplier: str
    documents: int
    quantity_milli: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one delivery cost to receive on average."""
        if self.documents == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.documents, rounding=Rounding.HALF_UP
        )


def _supplier_of(tx: Transaction) -> dict[str, str]:
    """Each receipt's id against the supplier it came from."""
    return {
        receipt.id: receipt.supplier_id for receipt in receiving.list_receipts(tx, limit=MAX_ROWS)
    }


def by_supplier(tx: Transaction) -> list[SupplierYield]:
    """Every supplier whose deliveries were charged for, the most expensive first."""
    suppliers = _supplier_of(tx)
    running: dict[str, list[int]] = {}
    for charge in handling.charges(tx, limit=MAX_ROWS):
        if charge.document_kind is not HandlingKind.RECEIPT:
            continue
        supplier = suppliers.get(charge.reference_id, charge.reference_id)
        row = running.setdefault(supplier, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_milli
        row[2] += charge.amount.cents
    found = [
        SupplierYield(
            supplier=supplier,
            documents=counts[0],
            quantity_milli=counts[1],
            amount=Money(counts[2]),
        )
        for supplier, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.supplier))
