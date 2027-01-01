"""How long after a period ends the bill goes out.

A bill for a period that ended three weeks ago is a bill the customer has already forgotten the
work for, and it is the warehouse's own delay rather than theirs. Both days are on the record -
the period's last day and the day the bill was issued - and nothing compares them, so the lag
sits there until somebody asks why the money is late.

This reads the issued bills back with that gap, by month of billing and by customer. Voided
bills are left out: a bill that was cancelled says nothing about how quickly the books close.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import invoicing, warehouse


@dataclass(frozen=True, slots=True)
class BillingLead:
    """One issued bill and the days between the period ending and the bill going out."""

    number: str
    customer: str
    period_start: date
    period_end: date
    issued_on: date

    @property
    def days(self) -> int:
        """How many whole days the period waited for its bill."""
        return max(0, (self.issued_on - self.period_end).days)


@dataclass(frozen=True, slots=True)
class LeadMonth:
    """One month of billing and how long its bills took to go out."""

    month: str
    bills: int
    days: int
    worst_days: int


def bills(tx: Transaction) -> list[BillingLead]:
    """Every issued bill, the longest wait first."""
    found: list[BillingLead] = []
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        found.append(
            BillingLead(
                number=invoice.number,
                customer=invoice.customer_code or "",
                period_end=invoice.period_end,
                period_start=invoice.period_start,
                issued_on=warehouse.calendar_day(tx, from_text(invoice.issued_at)),
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.number))


def monthly(tx: Transaction) -> list[LeadMonth]:
    """The same bills grouped by the month they billed for, oldest first."""
    months: dict[str, list[int]] = {}
    for row in bills(tx):
        month = f"{row.period_start.year:04d}-{row.period_start.month:02d}"
        months.setdefault(month, []).append(row.days)
    return [
        LeadMonth(
            month=month,
            bills=len(days),
            days=sum(days) // len(days),
            worst_days=max(days),
        )
        for month, days in sorted(months.items())
    ]
