"""How much of each month's billing had to be given back.

A credit-mix page says why the notes were given and a credit-size page says how big they are;
neither says whether the warehouse is getting better at billing. The rate is the measure of that: a
month that credited back two percent of what it billed is a month that mostly got it right, and a
month that credited back fifteen is a month the rate card and the work disagreed.

The month is the month the bill's period ended in, so the correction sits against the work it came
from. A credit against a bill that is no longer live is left out, for the same reason its money is.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import money_share


@dataclass(frozen=True, slots=True)
class CreditMonth:
    """One month of billing and the money credited back against it."""

    month: str
    billed: Money
    credited: Money

    @property
    def share(self) -> int:
        """The credited part of the month's billing, in basis points."""
        return money_share(self.credited, self.billed)


def by_month(tx: Transaction) -> list[CreditMonth]:
    """Every month with a live bill, oldest month first."""
    return bill_totals.credits_by_month(
        tx, lambda bill: bill.number, lambda credit: credit.invoice_number, CreditMonth
    )
