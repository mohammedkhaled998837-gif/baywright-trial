"""The tax the warehouse collected and has to hand over, month by month.

Tax on a bill is not the warehouse's money: it is collected on behalf of somebody else and sits in
the same account as the rent until it is paid across. A revenue page shows the total billed and
quietly counts the tax as income; a month with a large tax bill is a month whose cash is not the
warehouse's to spend, and nobody sees it unless the tax is added up on its own.

The month is the month the billed period began in, which is when the work happened and therefore
when the tax became due. Voided bills are left out: a bill cancelled says the tax was never owed,
and a credit note does not reduce the tax already charged on the bill it argues with.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import balance, invoicing

BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class TaxMonth:
    """One month of billing: what was charged before tax, the tax, and the total."""

    month: str
    bills: int
    net: Money
    tax: Money
    total: Money

    @property
    def rate(self) -> int:
        """The tax as a part of the net charged, in basis points."""
        if self.net.cents == 0:
            return 0
        return (
            Money(self.tax.cents)
            .scaled(numerator=BASIS_POINTS, denominator=self.net.cents, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction) -> list[TaxMonth]:
    """Every month with a live bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_start.year:04d}-{invoice.period_start.month:02d}"
        row = running.setdefault(month, [0, 0, 0, 0])
        row[0] += 1
        taxable = balance.taxable(tx, invoice)
        row[1] += taxable.net.cents
        row[2] += taxable.tax.cents
        row[3] += taxable.gross.cents
    return [
        TaxMonth(
            month=month,
            bills=counts[0],
            net=Money(counts[1]),
            tax=Money(counts[2]),
            total=Money(counts[3]),
        )
        for month, counts in sorted(running.items())
    ]


def total(tx: Transaction) -> Money:
    """All the tax the live bills collected."""
    return sum_money([row.tax for row in by_month(tx)])
