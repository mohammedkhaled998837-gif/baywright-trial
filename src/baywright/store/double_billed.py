"""Bills that cover the same days for the same customer, which is money billed twice.

A customer billed twice for one period pays twice unless somebody notices, and the bill check page
looks at one bill at a time so it cannot see it. The overlap is in the periods the bills state, and
two live bills for one customer whose periods share a day are either a duplicate or a bill that
should have been voided before the second was issued.

A period runs up to its end day, which the next bill starts with. Consecutive months share nothing,
and one day charged by both bills counts.
Voided bills are left out: a voided duplicate has already been unsaid and listing it would bury the
one still owed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing


@dataclass(frozen=True, slots=True)
class DoubleBill:
    """Two live bills for one customer whose periods share at least one day."""

    customer: str
    first: str
    second: str
    first_period: str
    second_period: str
    overlap_days: int
    money: Money


def overlapping(tx: Transaction) -> list[DoubleBill]:
    """Every pair of live bills for one customer that share a day, the most money first."""
    by_customer: dict[str, list[invoicing.Invoice]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        by_customer.setdefault(customer, []).append(invoice)
    found: list[DoubleBill] = []
    for customer, bills in by_customer.items():
        ordered = sorted(bills, key=lambda bill: (bill.period_start, bill.number))
        for index, first in enumerate(ordered):
            for second in ordered[index + 1 :]:
                # A supplement covers the identical window but different charges.
                if (
                    first.period_start == second.period_start
                    and first.period_end == second.period_end
                ):
                    sources = tx.query_all(
                        """SELECT l.source,l.source_id,COUNT(*) AS times
                           FROM invoice_line l JOIN invoice i ON i.id=l.invoice_id
                           WHERE i.number IN (?,?) GROUP BY l.source,l.source_id""",
                        (first.number, second.number),
                    )
                    if sources and all(row["times"] == 1 for row in sources):
                        continue
                days = _overlap(
                    first.period_start, first.period_end, second.period_start, second.period_end
                )
                if days == 0:
                    continue
                found.append(
                    DoubleBill(
                        customer=customer,
                        first=first.number,
                        second=second.number,
                        first_period=_period(first.period_start, first.period_end),
                        second_period=_period(second.period_start, second.period_end),
                        overlap_days=days,
                        money=Money(first.total.cents + second.total.cents),
                    )
                )
    return sorted(found, key=lambda row: (-row.money.cents, row.customer, row.first))


def _overlap(first_start: date, first_end: date, second_start: date, second_end: date) -> int:
    """How many days two periods share. Neither of them charges its end day."""
    return max(0, (min(first_end, second_end) - max(first_start, second_start)).days)


def _period(start: date, end: date) -> str:
    """A period as one column: the two days with a slash, so a row stays one line."""
    return f"{start.isoformat()}..{end.isoformat()}"
