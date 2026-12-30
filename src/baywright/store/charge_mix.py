"""How much of a bill is the shelf and how much is the work.

A total says what a customer pays and nothing about why. The two halves of a third-party
bill move for different reasons: storage rent grows with how long the stock sits and
carries almost none of the labour, while handling is charged per document and is where the
people are. A book that is all rent is a book of customers using the warehouse as an
attic; a book that is all handling has no floor under it. Either shape is a decision about
what the warehouse is for, and neither is visible in the number the customer sees.

The split comes from the bill's own lines - the amount the customer was charged - so the
parts add up to a bill that still stands, and a voided bill is left out of both halves.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import invoicing

STORAGE: Final[str] = "storage"
HANDLING: Final[str] = "handling"
OTHER: Final[str] = "other"
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class ChargeMix:
    """One customer or one month: the rent, the work, and anything else on the bill."""

    key: str
    storage: Money
    handling: Money
    other: Money
    storage_lines: int
    handling_lines: int
    other_lines: int

    @property
    def total(self) -> Money:
        """Everything the bills charged, which is the three parts added up."""
        return sum_money([self.storage, self.handling, self.other])

    @property
    def work_share(self) -> int:
        """The share of the bill that is handling work, in basis points."""
        total = self.total.cents
        if total == 0:
            return 0
        return (
            Money(self.handling.cents)
            .scaled(numerator=BASIS_POINTS, denominator=total, rounding=Rounding.HALF_UP)
            .cents
        )


def _empty() -> dict[str, int]:
    """One bucket's running totals, in cents and in lines."""
    return {
        STORAGE: 0,
        HANDLING: 0,
        OTHER: 0,
        "storage_lines": 0,
        "handling_lines": 0,
        "other_lines": 0,
    }


def _mix_of(totals: list[invoicing.SourceTotal]) -> list[ChargeMix]:
    """Turn the source totals into one row per bucket, rent against work."""
    running: dict[str, dict[str, int]] = {}
    for total in totals:
        row = running.setdefault(total.bucket, _empty())
        kind = total.source if total.source in (STORAGE, HANDLING) else OTHER
        row[kind] += total.amount.cents
        row[f"{kind}_lines"] += total.lines
    return [
        ChargeMix(
            key=bucket,
            storage=Money(row[STORAGE]),
            handling=Money(row[HANDLING]),
            other=Money(row[OTHER]),
            storage_lines=row["storage_lines"],
            handling_lines=row["handling_lines"],
            other_lines=row["other_lines"],
        )
        for bucket, row in running.items()
    ]


def by_customer(tx: Transaction, *, since: date | None = None) -> list[ChargeMix]:
    """Every customer's split, the largest bill first."""
    found = _mix_of(invoicing.amounts_by_source(tx, since=since))
    return sorted(found, key=lambda row: (-row.total.cents, row.key))


def by_month(tx: Transaction, *, since: date | None = None) -> list[ChargeMix]:
    """The same split by the month the billed period ended in, oldest month first."""
    found = _mix_of(invoicing.amounts_by_source(tx, since=since, by_month=True))
    return sorted(found, key=lambda row: row.key)
