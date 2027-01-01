"""How much was credited back each month, and what an average credit note came to.

A credit total says what the warehouse has given back altogether. It does not say whether the
money went back in one large note after a bad month or in a stream of small ones, and the two are
different problems: one large note is a single thing that went wrong, and a stream of small ones is
a rate that is wrong every week. The credit notes carry the day they were written, so the month and
the average are arithmetic over rows already on the record.

The month is the month the credit was written in, which is the month somebody decided the money was
not owed, not the month the bill it came off was issued.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import credit_notes, warehouse


@dataclass(frozen=True, slots=True)
class CreditMonth:
    """One month of credits: how many notes and what they gave back."""

    month: str
    notes: int
    credited: Money

    @property
    def average(self) -> Money:
        """What one credit note of that month came to on average."""
        if self.notes == 0:
            return Money(0)
        return Money(self.credited.cents).scaled(
            numerator=1, denominator=self.notes, rounding=Rounding.HALF_UP
        )


def by_month(tx: Transaction) -> list[CreditMonth]:
    """Every month with a credit note in it, oldest month first."""
    offset = warehouse.offset_hours(tx)
    running: dict[str, list[int]] = {}
    for credit in credit_notes.credit_notes(tx, live_only=True):
        local_day = day_of(credit.credited_at, offset_hours=offset)
        month = f"{local_day.year:04d}-{local_day.month:02d}"
        row = running.setdefault(month, [0, 0])
        row[0] += 1
        row[1] += credit.amount.cents
    return [
        CreditMonth(month=month, notes=counts[0], credited=Money(counts[1]))
        for month, counts in sorted(running.items())
    ]


def heaviest(tx: Transaction) -> CreditMonth | None:
    """The month that gave the most money back, or nothing if nothing was credited."""
    months = by_month(tx)
    if not months:
        return None
    return min(months, key=lambda month: (-month.credited.cents, month.month))
