"""The promises that moved: bills whose payment day was given more than once.

A customer who promises once and pays is telling the truth. A customer who promises four times
about the same bill is telling the person on the phone what they want to hear, and the number of
times the date moved is the only measure of it - each promise is a row, and the rows are kept
precisely because the trail is the fact.

So this counts the promises per bill and lists the ones that moved, with every date in order.
The current date is the one that matters for chasing; the whole list is what makes the pattern
visible, so both are shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import promises

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SlippedPromise:
    """One bill whose payment day was given more than once."""

    invoice: str
    customer: str
    moves: int
    dates: list[date]
    open: Money


def report(tx: Transaction, *, as_of: date) -> list[SlippedPromise]:
    """Every bill promised more than once, the most moved first."""
    grouped: dict[str, list[promises.PromiseStatus]] = {}
    for status in promises.promises(tx, as_of=as_of, limit=MAX_ROWS):
        grouped.setdefault(status.promise.invoice_number, []).append(status)
    found: list[SlippedPromise] = []
    for number, judged in grouped.items():
        if len(judged) < 2:
            continue
        found.append(
            SlippedPromise(
                invoice=number,
                customer=judged[0].promise.customer,
                moves=len(judged),
                dates=sorted(status.promise.promised_on for status in judged),
                open=Money(judged[0].open),
            )
        )
    return sorted(found, key=lambda row: (-row.moves, row.invoice))
