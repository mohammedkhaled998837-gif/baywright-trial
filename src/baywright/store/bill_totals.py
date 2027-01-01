"""Common counts and amounts for reports on issued bills."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, credit_notes, invoicing

Row = TypeVar("Row")
Group = Callable[[invoicing.Invoice], str]


def month(invoice: invoicing.Invoice) -> str:
    return f"{invoice.period_start.year:04d}-{invoice.period_start.month:02d}"


def customer(invoice: invoicing.Invoice) -> str:
    return invoice.customer_code or invoice.customer_id or "unknown"


def customer_code(invoice: invoicing.Invoice) -> str:
    return invoice.customer_code or ""


def live_by_customer(
    tx: Transaction,
    key: Group,
    amount: Callable[[invoicing.Invoice], Money],
    result: Callable[[str, int, Money], Row],
) -> list[Row]:
    running: dict[str, tuple[int, int]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        code = key(invoice)
        count, cents = running.get(code, (0, 0))
        running[code] = count + 1, cents + amount(invoice).cents
    return [result(code, count, Money(cents)) for code, (count, cents) in running.items()]


@dataclass(slots=True)
class _Tally:
    issued: int = 0
    affected: int = 0
    cents: int = 0

    def count(self, invoice: invoicing.Invoice, *, affected: bool) -> None:
        self.issued += 1
        if affected:
            self.affected += 1
            self.cents += invoice.total.cents


def disputes(tx: Transaction, group: Group) -> dict[str, _Tally]:
    """Only live bills count towards the dispute rate."""
    running: dict[str, _Tally] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is None:
            running.setdefault(group(invoice), _Tally()).count(
                invoice, affected=invoice.disputed_at is not None
            )
    return running


def voids(tx: Transaction, group: Group) -> dict[str, _Tally]:
    """The void rate includes every bill in the denominator."""
    running: dict[str, _Tally] = {}
    for invoice in invoicing.list_invoices(tx):
        running.setdefault(group(invoice), _Tally()).count(
            invoice, affected=invoice.voided_at is not None
        )
    return running


def credits_by_month(
    tx: Transaction,
    invoice_key: Group,
    credit_key: Callable[[credit_notes.Credit], str],
    result: Callable[[str, Money, Money], Row],
) -> list[Row]:
    """Attribute credits to the live bill's period, using the report's original join key."""
    periods: dict[str, str] = {}
    totals: dict[str, int] = {}
    credited: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        period = month(invoice)
        periods[invoice_key(invoice)] = period
        totals[period] = totals.get(period, 0) + balance.billed_net(tx, invoice).cents
    for credit in credit_notes.credit_notes(tx):
        known = periods.get(credit_key(credit))
        if known is not None:
            credited[known] = credited.get(known, 0) + credit.net.cents
    return [
        result(period, Money(cents), Money(credited.get(period, 0)))
        for period, cents in sorted(totals.items())
    ]
