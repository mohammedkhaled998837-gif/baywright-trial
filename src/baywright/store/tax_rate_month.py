"""Which tax rate each month was billed at, and what tax it produced.

A tax page says what tax was charged and at which rates; it does not say when a rate came into use.
A rate that changed mid-quarter shows up in a month whose bills are split between two rates, and a
month that used a rate nobody meant to use looks exactly like a month that did not. The rate is on
every bill, so the month a rate first appeared in is arithmetic over rows already on the record.

The month is the month the billed period ended in. Zero is a rate like any other: a book billed at
no tax in a month where every other month charged one is a setting that was wrong, not an absence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RateMonth:
    """One tax rate in one month: how many bills used it and what tax it produced."""

    month: str
    basis_points: int
    bills: int
    tax: Money

    @property
    def percent(self) -> str:
        """The rate as a percentage, with the two decimals a rate is usually written in."""
        return f"{self.basis_points / 100:.2f}"


def by_month(tx: Transaction) -> list[RateMonth]:
    """Every month and rate with a live bill in it, oldest month first, the most tax first."""
    running: dict[tuple[str, int], list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault((month, invoice.tax_basis_points), [0, 0])
        row[0] += 1
        row[1] += invoice.tax.cents
    found = [
        RateMonth(month=month, basis_points=points, bills=counts[0], tax=Money(counts[1]))
        for (month, points), counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.month, -row.tax.cents, row.basis_points))


def rates(tx: Transaction) -> list[int]:
    """The rates the book has been billed at, smallest first, with no repeats."""
    seen: set[int] = set()
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        seen.add(invoice.tax_basis_points)
    return sorted(seen)
