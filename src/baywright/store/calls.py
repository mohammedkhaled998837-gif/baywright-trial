"""Who to ring today: the promises due soon, and the late bills nobody promised on.

Two kinds of work on one list. A promise whose day is close is a call that keeps a
customer to something they already agreed, and it is worth making before the day passes
rather than after. A late bill with no promise standing on it is a call nobody has made -
the money is late and there is no date to hold anybody to.

Both come from the modules that own the facts: promises judged by :mod:`promises` and
lateness from :mod:`overdue`. Nothing here recomputes either. A bill that carries a
standing promise is left out of the overdue half even when it is late, because it already
appears as a promise and calling twice about one bill is how a customer stops answering.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import overdue, partners, promises

MAX_INVOICES: Final[int] = 500
PROMISE: Final[str] = "promise"
LATE: Final[str] = "late"


@dataclass(frozen=True, slots=True)
class Call:
    """One reason to ring a customer, and what it is worth."""

    invoice: str
    customer: str
    kind: str
    on: date | None
    days: int
    open: Money
    phone: str | None = None

    @property
    def ringable(self) -> bool:
        """Whether there is a number to make this call on."""
        return bool(self.phone)


def calls(
    tx: Transaction, *, as_of: date, within_days: int = 7, customer: str | None = None
) -> list[Call]:
    """The promises falling due in the window, then the late bills with none standing.

    ``within_days`` bounds the promise half only: a promise due in three months is not a
    call this week, but a bill a month late is a call whatever the window says.
    """
    if within_days < 0:
        raise ConflictError("the window cannot be negative", within_days=within_days)
    standing: dict[str, date] = {}
    found: list[Call] = []
    for status in promises.promises(tx, as_of=as_of, limit=MAX_INVOICES):
        if status.kept or status.broken:
            continue
        promised = status.promise.promised_on
        standing[status.promise.invoice_number] = promised
        if (promised - as_of).days > within_days:
            continue
        found.append(
            Call(
                invoice=status.promise.invoice_number,
                customer=status.promise.customer,
                kind=PROMISE,
                on=promised,
                days=(promised - as_of).days,
                open=Money(status.open),
            )
        )
    for entry in overdue.overdue(tx, as_of=as_of):
        if entry.number in standing:
            continue
        found.append(
            Call(
                invoice=entry.number,
                customer=entry.customer,
                kind=LATE,
                on=entry.due_on,
                days=entry.days_overdue,
                open=entry.open,
            )
        )
    numbers = {
        partner.code: partner.phone for partner in partners.list_partners(tx, limit=MAX_INVOICES)
    }
    found = [
        Call(
            invoice=call.invoice,
            customer=call.customer,
            kind=call.kind,
            on=call.on,
            days=call.days,
            open=call.open,
            phone=numbers.get(call.customer),
        )
        for call in found
    ]
    if customer is not None:
        found = [call for call in found if call.customer == customer]
    # The late bills first, the latest first; then the promises, the nearest first.
    return sorted(
        found,
        key=lambda call: (0, -call.days) if call.kind == LATE else (1, call.days),
    )
