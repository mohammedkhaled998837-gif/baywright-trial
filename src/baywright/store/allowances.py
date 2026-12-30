"""What the warehouse gave up and what it gave back, by the reason somebody wrote.

Two records take money off a bill: the write-off, where the debt is given up for good, and the
credit, where the charge itself was wrong. Both carry a reason, and the reasons are the only
place the pattern lives - five write-offs for one reason is a customer, five for five different
reasons is a process that is not working.

So this groups both by the words somebody typed, biggest first. The reasons are not tidied:
somebody wrote them in a hurry, and rewriting them here would hide the very variation that
says the paperwork is being made up as it goes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, warehouse, writeoff

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Allowance:
    """One reason, and what it cost in write-offs and in credits."""

    reason: str
    written_off: int
    credited: int
    written_off_money: Money
    credited_money: Money

    @property
    def total(self) -> Money:
        """Everything the reason cost, either way."""
        return Money(self.written_off_money.cents + self.credited_money.cents)


def report(tx: Transaction, *, since: date | None = None) -> list[Allowance]:
    """Every reason money was given up or given back for, the most costly first."""
    offset = warehouse.offset_hours(tx)
    buckets: dict[str, dict[str, int]] = {}
    for entry in writeoff.writeoffs(tx, limit=MAX_ROWS):
        if since is not None and day_of(entry.written_off_at, offset_hours=offset) < since:
            continue
        bucket = buckets.setdefault(
            entry.reason.strip(), {"wo": 0, "cr": 0, "wo_cents": 0, "cr_cents": 0}
        )
        bucket["wo"] += 1
        bucket["wo_cents"] += entry.amount.cents
    for note in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if since is not None and day_of(note.credited_at, offset_hours=offset) < since:
            continue
        bucket = buckets.setdefault(
            note.reason.strip(), {"wo": 0, "cr": 0, "wo_cents": 0, "cr_cents": 0}
        )
        bucket["cr"] += 1
        bucket["cr_cents"] += note.amount.cents
    return sorted(
        [
            Allowance(
                reason=reason,
                written_off=counts["wo"],
                credited=counts["cr"],
                written_off_money=Money(counts["wo_cents"]),
                credited_money=Money(counts["cr_cents"]),
            )
            for reason, counts in buckets.items()
        ],
        key=lambda entry: (-entry.total.cents, entry.reason),
    )
