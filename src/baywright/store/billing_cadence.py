"""How often each customer is actually billed, measured between their own bills.

A customer on a monthly cycle whose bills arrive every seven weeks is being billed late four times
a year, and nothing says so: each bill is issued on its own and looks fine, and the gap between
two of them is a fact about the pair that no page keeps. The days between consecutive bills are
on the record - each bill carries the period it covers - and nothing subtracts them.

The measure is the gap between the end of one bill's period and the end of the next, because that
is the cycle the customer is on: a bill for March and the next for May means April was never
billed, whatever days the two documents were written on. A customer with one bill has no cadence
yet and is left out rather than given a gap of zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Cadence:
    """One customer's bills and the gaps between them."""

    customer: str
    bills: int
    shortest: int
    longest: int
    gap_total: int

    @property
    def average(self) -> int:
        """The average gap in days, which is the cycle the customer is really on."""
        return self.longest if self.bills < 2 else self.gap_total // (self.bills - 1)


def by_customer(tx: Transaction) -> list[Cadence]:
    """Every customer with more than one live bill, the longest cycle first."""
    periods: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        periods.setdefault(invoice.customer_code or "", []).append(invoice.period_end.toordinal())
    found: list[Cadence] = []
    for customer, days in periods.items():
        days.sort()
        gaps = [later - earlier for earlier, later in zip(days, days[1:], strict=False)]
        if not gaps:
            continue
        found.append(
            Cadence(
                customer=customer,
                bills=len(days),
                shortest=min(gaps),
                longest=max(gaps),
                gap_total=sum(gaps),
            )
        )
    return sorted(found, key=lambda row: (-row.longest, row.customer))
