"""What part of each month's billing was given back in credit notes.

A credit page says what was given back each month; it does not say what part of the month's own
billing that was. A month that billed a thousand and gave back three hundred is a month that
produced seven hundred, and a book whose billing is growing while its credits grow faster is a book
buying revenue. The bills and the notes against them are both on the record.

The share is of the subtotal billed that month, before tax, because tax is never the warehouse's to
give back. A voided bill is left out of both sides: it was billed and unsaid.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import money_share


@dataclass(frozen=True, slots=True)
class CreditShareMonth:
    """One month: what it billed, what was given back, and the part that was."""

    month: str
    billed: Money
    credited: Money

    @property
    def share_basis_points(self) -> int:
        """The credited money as a part of the month's billing."""
        return money_share(self.credited, self.billed)


def by_month(tx: Transaction) -> list[CreditShareMonth]:
    """Every month with a live bill in it, oldest month first."""
    return bill_totals.credits_by_month(
        tx, lambda bill: bill.id, lambda credit: credit.invoice_id, CreditShareMonth
    )
