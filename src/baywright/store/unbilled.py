"""The charges that were priced and never made it onto a bill.

Billing prices a period and writes a charge; invoicing gathers those charges into a number
the customer is sent. Between the two there is a gap nothing watches: a period priced after
its bill had already gone out, a bill voided because it named the wrong customer, a charge
raised by a re-run. The work happened, the warehouse paid for it, and no report asks
whether the money ever left.

So this reads the charges back and keeps the ones no live bill carries a line for. It is
the money side of a missing receipt: the charge is on the books, the bill is not, and the
only place the two would have met is a total somebody has to check.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import billing, handling, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Unbilled:
    """One charge with no line on a live bill."""

    kind: str
    charge_id: str
    period_start: date
    period_end: date
    amount: Money
    currency: str


@dataclass(frozen=True, slots=True)
class UnbilledPeriod:
    """One period's worth of charges still waiting for a bill."""

    period_start: date
    period_end: date
    kind: str
    charges: int
    amount: Money


def charges(tx: Transaction) -> list[Unbilled]:
    """Every charge no live bill carries, the oldest period first."""
    billed = invoicing.billed_source_ids(tx)
    found: list[Unbilled] = []
    for rented in billing.charges(tx, limit=MAX_ROWS):
        if rented.id in billed:
            continue
        found.append(
            Unbilled(
                kind="storage",
                charge_id=rented.id,
                period_start=rented.period_start,
                period_end=rented.period_end,
                amount=rented.amount,
                currency=rented.currency,
            )
        )
    for worked in handling.charges(tx, limit=MAX_ROWS):
        if worked.id in billed:
            continue
        found.append(
            Unbilled(
                kind="handling",
                charge_id=worked.id,
                period_start=worked.period_start,
                period_end=worked.period_end,
                amount=worked.amount,
                currency=worked.currency,
            )
        )
    return sorted(found, key=lambda row: (row.period_start, row.kind, row.charge_id))


def by_period(tx: Transaction) -> list[UnbilledPeriod]:
    """The same charges gathered by the period they priced, oldest period first."""
    running: dict[tuple[date, date, str], list[int]] = {}
    for charge in charges(tx):
        key = (charge.period_start, charge.period_end, charge.kind)
        row = running.setdefault(key, [0, 0])
        row[0] += 1
        row[1] += charge.amount.cents
    return [
        UnbilledPeriod(
            period_start=start,
            period_end=end,
            kind=kind,
            charges=counts[0],
            amount=Money(counts[1]),
        )
        for (start, end, kind), counts in sorted(running.items())
    ]


def total(tx: Transaction) -> Money:
    """What all the unbilled charges come to, which is money nobody has been asked for."""
    return sum_money([charge.amount for charge in charges(tx)])
