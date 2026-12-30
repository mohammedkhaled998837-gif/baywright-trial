"""What the late-fee policy has earned and what was actually put on the bills.

A late fee is a rule the warehouse wrote down and then has to remember to apply. The quote is
computed from the open money and the days late, so it is always current; the charge only exists
if somebody ran the pass. Between the two sits money the policy says is owed and no bill asks
for, which is invisible because each half is on its own page and neither is wrong on its own.

The fee a bill already carries is recognised by the reason the pass writes, which starts with
"late fee". That is a string match, and it is the honest one: a fee an operator typed by hand
for the same reason is a fee the customer was charged, and a fee that was charged and then
reversed is not on the bill at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import fees, invoicing, late_fees

MAX_ROWS: Final[int] = 500
LATE_FEE_REASON: Final[str] = "late fee"


@dataclass(frozen=True, slots=True)
class LateFeeGap:
    """One bill the policy says has earned a fee, against what the bill carries."""

    invoice: str
    customer: str
    days_late: int
    quoted: Money
    charged: Money

    @property
    def gap(self) -> Money:
        """What the policy has earned and the bill does not ask for."""
        return Money(max(0, self.quoted.cents - self.charged.cents))


def _charged_by_invoice(tx: Transaction) -> dict[str, int]:
    """What each bill already carries in late fees, by invoice number."""
    found: dict[str, int] = {}
    for fee in fees.fees(tx, limit=MAX_ROWS):
        if not fee.reason.strip().lower().startswith(LATE_FEE_REASON):
            continue
        found[fee.invoice_number] = found.get(fee.invoice_number, 0) + fee.amount.cents
    return found


def gaps(tx: Transaction, *, as_of: date) -> list[LateFeeGap]:
    """Every bill with a fee earned and not charged, the largest gap first."""
    live = {
        invoice.number
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }
    charged = _charged_by_invoice(tx)
    found: list[LateFeeGap] = []
    for quote in late_fees.quote_by_policy(tx, as_of=as_of):
        if quote.number not in live:
            continue
        found.append(
            LateFeeGap(
                invoice=quote.number,
                customer=quote.customer,
                days_late=quote.days_late,
                quoted=quote.fee,
                charged=Money(charged.get(quote.number, 0)),
            )
        )
    return sorted(found, key=lambda row: (-row.gap.cents, row.invoice))


def total(tx: Transaction, *, as_of: date) -> Money:
    """What every bill's uncharged late fee comes to."""
    return Money(sum(row.gap.cents for row in gaps(tx, as_of=as_of)))
