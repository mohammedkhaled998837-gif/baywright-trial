"""
Which suppliers' deliveries keep disagreeing with the ledger.

The gap page lists the receipts; a list of receipts is a week of work. The question a buyer
asks is which supplier keeps getting it wrong, because that is a conversation with one
company rather than fifty corrections.

So the same gaps are added up per supplier: how many lines are off, how much stock that is,
and the day of the last one. A supplier with one gap a year is noise; a supplier with a gap
on every delivery is a loading dock that counts differently from the paperwork.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import partners, receipt_gaps, receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierGaps:
    """One supplier: how many receipt lines are off and by how much."""

    code: str
    name: str
    lines: int
    gap: Quantity

    @property
    def short(self) -> bool:
        """Whether the supplier's deliveries moved less than their paperwork claimed."""
        return self.gap.milli < 0


@dataclass(frozen=True, slots=True)
class SupplierGapReport:
    """Every supplier with a gap, the largest first."""

    checked: int
    suppliers: list[SupplierGaps]

    @property
    def gap(self) -> Quantity:
        """How much stock is unaccounted for across every supplier."""
        total = Quantity.zero()
        for supplier in self.suppliers:
            total = total + supplier.gap
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> SupplierGapReport:
    """Add the receipt gaps up per supplier."""
    found = receipt_gaps.report(tx, limit=limit)
    suppliers = {partner.code: partner for partner in partners.list_partners(tx, limit=limit)}
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    owner: dict[str, str] = {}
    for receipt in receiving.list_receipts(tx, limit=limit):
        owner[receipt.number] = codes.get(receipt.supplier_id, receipt.supplier_id)
    counted: dict[str, tuple[str, int, int]] = {}
    for gap in found.gaps:
        code = owner.get(gap.number, "")
        name = suppliers[code].name if code in suppliers else code
        current_name, lines, total = counted.get(code, (name, 0, 0))
        counted[code] = (current_name, lines + 1, total + gap.gap.milli)
    rows = [
        SupplierGaps(code=code, name=name, lines=lines, gap=Quantity(total))
        for code, (name, lines, total) in counted.items()
    ]
    rows.sort(key=lambda row: (-abs(row.gap.milli), row.code))
    return SupplierGapReport(checked=found.checked, suppliers=rows)
