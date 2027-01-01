"""How many days each month's bills covered, and what an average day of them earned.

A month of billing is read as a month of storage, and it is not always: a run that billed
twenty-eight days in February and thirty-one in March earned different money for the same
shelves, and a run that billed eleven days because the customer came on late is not a month at all.
The bills carry the days they cover and the money they came to, so the days and the money per day
are arithmetic over rows already on the record.

The month is the month the billed period began in, which is the month the work happened. The
money is the subtotal, before tax, because tax is not earned by the shelf. A supplement adds
money to a period and no days.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing


@dataclass(frozen=True, slots=True)
class DaysMonth:
    """One month of billing: how many bills, how many days they covered, and what they came to."""

    month: str
    bills: int
    days: int
    charged: Money
    periods: int = 0

    @property
    def average_days(self) -> int:
        """How many days one billed period of that month covered on average, to the nearest day."""
        if self.periods == 0:
            return 0
        whole, remainder = divmod(self.days, self.periods)
        return whole + 1 if remainder * 2 >= self.periods else whole

    @property
    def per_day(self) -> Money:
        """What one day of storage earned that month on average."""
        if self.days == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.days, rounding=Rounding.HALF_UP
        )


def by_month(tx: Transaction) -> list[DaysMonth]:
    """Every month with a live bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    seen = set()
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_start.year:04d}-{invoice.period_start.month:02d}"
        row = running.setdefault(month, [0, 0, 0, 0])
        row[0] += 1
        row[2] += invoice.subtotal.cents
        period = (invoice.customer_id, invoice.period_start, invoice.period_end)
        if period not in seen:
            seen.add(period)
            row[1] += invoice.days
            row[3] += 1
    return [
        DaysMonth(
            month=month,
            bills=counts[0],
            days=counts[1],
            charged=Money(counts[2]),
            periods=counts[3],
        )
        for month, counts in sorted(running.items())
    ]
