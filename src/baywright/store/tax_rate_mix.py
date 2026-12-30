"""Which tax rates the warehouse has charged, and how much money sat at each.

A tax return is filed per rate, and the bills carry the rate they were charged at, so the split is
on the record already. Without it, a change of rate looks like a change in the business: the money
billed moves and the reason is a percentage nobody wrote down in one place.

The share is of the tax collected, because that is the pot a rate change moves. A bill charged at
no tax is on the page as its own row rather than left out: zero is a rate the warehouse applied,
and hiding it would make the total of the other rates look like the whole return.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class RateMix:
    """One tax rate, the bills charged at it, and the tax they produced."""

    basis_points: int
    bills: int
    net: Money
    tax: Money

    @property
    def label(self) -> str:
        """The rate as a percentage with two decimals, which is how a return states it."""
        return f"{self.basis_points / 100:.2f}%"


def by_rate(tx: Transaction) -> list[tuple[RateMix, int]]:
    """Each rate used, the one that produced most tax first, with its part of the tax."""
    running: dict[int, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.tax_basis_points, [0, 0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
        row[2] += invoice.tax.cents
    whole = sum_money([Money(counts[2]) for counts in running.values()])
    found = [
        RateMix(
            basis_points=rate,
            bills=counts[0],
            net=Money(counts[1]),
            tax=Money(counts[2]),
        )
        for rate, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.tax.cents, row.basis_points))
    return [(row, _share_of(row.tax, whole)) for row in ranked]


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
