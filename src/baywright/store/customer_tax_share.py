"""What part of the tax charged each customer's bills produced.

A tax total says what the warehouse owes the tax authority; it does not say whose sales it came
from.
A customer who is a tenth of the billing and a fifth of the tax is a customer whose goods carry a
different rate, which is either a rule that applies to them or a setting that does not. The bills
carry the customer and the tax, so the share is arithmetic over rows already on the record.

The share is of the tax, not of the billing. A customer billed a great deal at no tax is a real case
and it must not read as a fifth of the tax: that is what this page is for.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, bill_totals
from baywright.store.report_shares import share_of

_share_of = share_of


@dataclass(frozen=True, slots=True)
class CustomerTax:
    """One customer: the tax their bills produced and the part of the whole that is."""

    customer: str
    bills: int
    tax: Money


def by_customer(tx: Transaction) -> list[tuple[CustomerTax, int]]:
    """Each customer with a live bill, the one who produced most tax first."""
    found = bill_totals.live_by_customer(
        tx, bill_totals.customer, lambda bill: balance.taxable(tx, bill).tax, CustomerTax
    )
    whole = sum(row.tax.cents for row in found)
    ranked = sorted(found, key=lambda row: (-row.tax.cents, row.customer))
    return [(row, _share_of(row.tax.cents, whole)) for row in ranked]
