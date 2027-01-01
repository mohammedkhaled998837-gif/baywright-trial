"""
Customers stopped by hand, and how long the stop has stood.

A credit hold is a decision somebody made on a day, and nothing in the warehouse lifts it.
Stock stops shipping, the customer rings, and the hold is found to be a fortnight old and
older than the bill that caused it.

Each held customer is listed with the day the hold was put on, how long it has stood and the
day it was supposed to be looked at again. A hold with no review day is one nobody agreed to
revisit, which is the state that lasts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.store import partners, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class HeldPartner:
    """One customer stopped by hand: since when, why and when somebody meant to look again."""

    code: str
    name: str
    held_on: date | None
    days_held: int | None
    review_on: date | None
    reason: str


@dataclass(frozen=True, slots=True)
class HoldAgingReport:
    """Every manually held customer, the oldest hold first."""

    as_of: date
    partners: list[HeldPartner]

    @property
    def oldest(self) -> int | None:
        """The age in days of the oldest hold."""
        ages = [partner.days_held for partner in self.partners if partner.days_held is not None]
        if not ages:
            return None
        return max(ages)

    @property
    def due_review(self) -> int:
        """How many holds were meant to be looked at again by the read day."""
        return sum(
            1
            for partner in self.partners
            if partner.review_on is not None and partner.review_on <= self.as_of
        )


@historical
def report(tx: Transaction, *, as_of: date, limit: int | None = None) -> HoldAgingReport:
    """Read the customers held by hand, the oldest hold first."""
    offset = warehouse.offset_hours(tx)
    rows: list[HeldPartner] = []
    for partner in partners.list_partners(tx, limit=limit):
        if partner.credit_hold_at is None:
            continue
        held_on = day_of(partner.credit_hold_at, offset_hours=offset)
        rows.append(
            HeldPartner(
                code=partner.code,
                name=partner.name,
                held_on=held_on,
                days_held=(as_of - held_on).days,
                review_on=partner.credit_hold_review_on,
                reason=partner.credit_hold_reason or "",
            )
        )
    rows.sort(key=lambda row: (row.held_on or date.min, row.code))
    return HoldAgingReport(as_of=as_of, partners=rows)
