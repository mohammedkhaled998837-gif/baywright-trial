"""How the billed money is spread over the size of a bill.

A book of forty small bills and a book of four large ones can bill the same total and cost very
different amounts to run: every bill is a document, a check and a phone call when it is wrong,
and the small ones carry the same cost as the large ones. The totals are already on the bills,
so the spread is arithmetic over what was billed and nothing else.

The bands are fixed rather than fitted to the data, because a page whose buckets move is a page
two people cannot compare, and a bill of exactly a band's ceiling belongs to that band rather
than the next one - a boundary that is stated is a boundary nobody argues about.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500

BANDS: Final[tuple[tuple[str, int, int | None], ...]] = (
    ("under 100", 0, 9_999),
    ("100 to 500", 10_000, 50_000),
    ("500 to 2000", 50_001, 200_000),
    ("over 2000", 200_001, None),
)


@dataclass(frozen=True, slots=True)
class SizeBand:
    """One band of bill size, with how many bills are in it and what they are worth."""

    label: str
    bills: int
    amount: Money


def _band_of(cents: int) -> str:
    """Which fixed band a bill's total falls in."""
    for label, low, high in BANDS:
        if cents >= low and (high is None or cents <= high):
            return label
    return BANDS[-1][0]


def bands(tx: Transaction) -> list[SizeBand]:
    """Every band with a live bill in it, smallest band first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(_band_of(invoice.total.cents), [0, 0])
        row[0] += 1
        row[1] += invoice.total.cents
    return [
        SizeBand(label=label, bills=counts[0], amount=Money(counts[1]))
        for label, _low, _high in BANDS
        if (counts := running.get(label)) is not None
    ]
