"""Bills that cover the same days for the same customer, which is money billed twice.

A customer billed twice for one period pays twice unless somebody notices, and the bill check page
looks at one bill at a time so it cannot see it. The overlap is in the periods the bills state, and
two live bills for one customer whose periods share a day are either a duplicate or a bill that
should have been voided before the second was issued.

An overlap of one day counts, because two bills that both charge the first of March charge it twice.
Voided bills are left out: a voided duplicate has already been unsaid and listing it would bury the
one still owed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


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
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        by_customer.setdefault(customer, []).append(invoice)
    found: list[DoubleBill] = []
    for customer, bills in by_customer.items():
        ordered = sorted(bills, key=lambda bill: (bill.period_start, bill.number))
        for index, first in enumerate(ordered):
            for second in ordered[index + 1 :]:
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
    """How many days two periods share, counting both ends, or zero when they do not meet."""
    start = max(first_start, second_start)
    end = min(first_end, second_end)
    if end < start:
        return 0
    return (end - start).days + 1


def _period(start: date, end: date) -> str:
    """A period as one column: the two days with a slash, so a row stays one line."""
    return f"{start.isoformat()}..{end.isoformat()}"
