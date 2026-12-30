"""Every rate the warehouse has set, when it started, and whether anything was priced at it.

A rate card is edited in place over time: a rate is set from a date and the next one supersedes it,
and the history is a list of rows that look equally important. What matters is which of them ever
priced anything. A rate set from a date that no charge used is a decision that never reached a
bill - a typo in the date, a change that was superseded before the next run - and it is invisible
on a page that lists rates by their value.

The count is by the rate itself: a charge copies the rate it was priced at, so the charges that
match a rate row's value are the ones it produced. Two rates with the same value are one value and
cannot be told apart from the charges, which is why the page reports them together rather than
inventing a distinction the data does not have.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import billing, handling, tariff

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RateRow:
    """One rate the warehouse set, and how many charges were priced at its value."""

    kind: str
    rate_kind: str
    cents: int
    effective_from: date
    charges: int

    @property
    def used(self) -> bool:
        """Whether any charge was priced at this rate."""
        return self.charges > 0


def _storage_rates(tx: Transaction) -> list[tuple[str, int, date]]:
    """Every storage rate, as (kind of location, cents per unit-day, from when)."""
    rows = tariff.rates(tx, tariff=billing.TARIFF, kind=None, limit=MAX_ROWS)
    return [
        (
            str(row["location_kind"]),
            int(row["cents_per_unit_day"]),
            date.fromisoformat(str(row["effective_from"])),
        )
        for row in rows
    ]


def _handling_rates(tx: Transaction) -> list[tuple[str, int, date]]:
    """Every handling rate, as (kind of document, cents per unit, from when)."""
    rows = tariff.rates(tx, tariff=handling.TARIFF, kind=None, limit=MAX_ROWS)
    return [
        (
            str(row["document_kind"]),
            int(row["cents_per_unit"]),
            date.fromisoformat(str(row["effective_from"])),
        )
        for row in rows
    ]


def rates(tx: Transaction) -> list[RateRow]:
    """Every rate set, the newest first, with the charges priced at its value."""
    storage_used: dict[int, int] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        storage_used[charge.cents_per_unit_day] = storage_used.get(charge.cents_per_unit_day, 0) + 1
    handling_used: dict[int, int] = {}
    for handled in handling.charges(tx, limit=MAX_ROWS):
        handling_used[handled.cents_per_unit] = handling_used.get(handled.cents_per_unit, 0) + 1
    found: list[RateRow] = []
    for kind, cents, start in _storage_rates(tx):
        found.append(
            RateRow(
                kind="storage",
                rate_kind=kind,
                cents=cents,
                effective_from=start,
                charges=storage_used.get(cents, 0),
            )
        )
    for kind, cents, start in _handling_rates(tx):
        found.append(
            RateRow(
                kind="handling",
                rate_kind=kind,
                cents=cents,
                effective_from=start,
                charges=handling_used.get(cents, 0),
            )
        )
    return sorted(
        found, key=lambda row: (row.effective_from, row.kind, row.rate_kind), reverse=True
    )


def unused(tx: Transaction) -> list[RateRow]:
    """Only the rates no charge was ever priced at."""
    return [row for row in rates(tx) if not row.used]


def charged(tx: Transaction, *, cents: int) -> Money:
    """What the charges priced at one rate came to, which says what the rate earned."""
    total = 0
    for charge in billing.charges(tx, limit=MAX_ROWS):
        if charge.cents_per_unit_day == cents:
            total += charge.amount.cents
    for handled in handling.charges(tx, limit=MAX_ROWS):
        if handled.cents_per_unit == cents:
            total += handled.amount.cents
    return Money(total)
