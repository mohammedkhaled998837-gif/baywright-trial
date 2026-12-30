"""How much of each month's billing was given up on.

A write-off list says what was given up and why; it does not say whether giving up is rare or
routine. The rate is the question a credit controller is actually asked: a month that wrote off one
percent of what it billed is a month with a bad debt, and a month that wrote off a tenth is a month
whose customers were never checked.

The month is the month the bill's period ended in, so the write-off sits against the work it came
from rather than against the month somebody finally gave up. The share is of what those months
billed, which is the only denominator the write-off can be compared with.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing, writeoff

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class WriteOffMonth:
    """One month of billing and the money given up on it."""

    month: str
    billed: Money
    given_up: Money

    @property
    def share(self) -> int:
        """The given-up part of the month's billing, in basis points."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.given_up.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_month(tx: Transaction) -> list[WriteOffMonth]:
    """Every month with a live bill or a write-off in it, oldest month first."""
    running: dict[str, list[int]] = {}
    months: dict[str, str] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        months[invoice.number] = month
        row = running.setdefault(month, [0, 0])
        row[0] += invoice.subtotal.cents
    for given_up in writeoff.writeoffs(tx, limit=MAX_ROWS):
        known = months.get(given_up.invoice_number)
        if known is None:
            continue
        given_row = running.setdefault(known, [0, 0])
        given_row[1] += given_up.amount.cents
    return [
        WriteOffMonth(month=month, billed=Money(counts[0]), given_up=Money(counts[1]))
        for month, counts in sorted(running.items())
    ]
