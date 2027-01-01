"""Which customers the collected tax comes from.

Tax is collected per bill, and a warehouse handing over a quarter's tax has no way of saying which
customers produced it - which is the first question asked when a rate is queried or a return looks
wrong. The bills carry the customer and the tax, so the split is arithmetic over the same rows the
return is built from.

The share is of the tax collected, not of the money billed, because the two do not move together: a
customer on a lower rate can be a large part of the revenue and a small part of the tax. A voided
bill collected nothing and is left out.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import balance, bill_totals
from baywright.store.report_shares import money_share as _share_of


@dataclass(frozen=True, slots=True)
class CustomerTax:
    """One customer's tax, and its part of the tax collected."""

    customer: str
    bills: int
    tax: Money


def by_customer(tx: Transaction) -> list[tuple[CustomerTax, int]]:
    """Each customer's tax, the largest first, with its part of the tax collected."""
    found = bill_totals.live_by_customer(
        tx, bill_totals.customer_code, lambda bill: balance.taxable(tx, bill).tax, CustomerTax
    )
    whole = sum_money([row.tax for row in found])
    ranked = sorted(found, key=lambda row: (-row.tax.cents, row.customer))
    return [(row, _share_of(row.tax, whole)) for row in ranked]
