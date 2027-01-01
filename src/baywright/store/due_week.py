"""What is due in the next week, the next month, and what is already late.

An overdue page looks backwards: it says what should have arrived. A cash week needs the other
direction - what is going to arrive, and when - because the money that is already late is a
collection call and the money due on Friday is a plan. The due day is on every bill and the open
money is on the balance, so the two together are arithmetic nobody has to guess at.

The bands are fixed and stated: what is late, the next seven days, the eight to thirty days after
that, and everything later. A bill with no due date is left out, because a bill nobody dated has no
day to be in and inventing one would put money in a week it may never arrive in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import balance, invoicing
from baywright.store.history import historical

BANDS: Final[tuple[tuple[str, int, int | None], ...]] = (
    ("late", -100_000, -1),
    ("next 7 days", 0, 7),
    ("8 to 30 days", 8, 30),
    ("later", 31, None),
)


@dataclass(frozen=True, slots=True)
class DueBand:
    """One band of due days, with the bills in it and what they owe."""

    label: str
    bills: int
    amount: Money


def _band_of(days: int) -> str:
    """Which fixed band a bill due in this many days falls in."""
    for label, low, high in BANDS:
        if days >= low and (high is None or days <= high):
            return label
    return BANDS[-1][0]


@historical
def bands(tx: Transaction, *, as_of: date) -> list[DueBand]:
    """The open money in each band of due days, the latest band first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None or invoice.due_on is None:
            continue
        owed = balance.outstanding_of(tx, invoice.id).cents
        if owed <= 0:
            continue
        due = date.fromisoformat(invoice.due_on)
        row = running.setdefault(_band_of((due - as_of).days), [0, 0])
        row[0] += 1
        row[1] += owed
    return [
        DueBand(label=label, bills=counts[0], amount=Money(counts[1]))
        for label, _low, _high in BANDS
        if (counts := running.get(label)) is not None
    ]


@historical
def next_days(tx: Transaction, *, as_of: date, days: int = 7) -> Money:
    """What is due inside the next few days, which is the week's plan."""
    edge = as_of + timedelta(days=days)
    due: list[Money] = []
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None or invoice.due_on is None:
            continue
        when = date.fromisoformat(invoice.due_on)
        if when < as_of or when > edge:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents > 0:
            due.append(owed)
    return sum_money(due)
