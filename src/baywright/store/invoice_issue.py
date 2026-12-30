"""Issuing an invoice: the checks, the charges it collects, and the tax on them.

Reading a bill lives in :mod:`baywright.store.invoicing`; this module is the one moment a
bill is written. Issuing is the only place the two questions are asked - is there
anything to bill, and does the number already exist - and the answers are refusals, not
repairs: an invoice with no charges behind it tells a customer nothing, and a period
billed twice is a conversation nobody wants.

The subtotal, the rate and the tax are all stored on the row, so the total can be
recomputed from what the bill shows. A bill whose arithmetic cannot be checked is a bill
nobody can argue with.
"""

from __future__ import annotations

from datetime import date, timedelta

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.spec.enums import PartnerRole
from baywright.store import billing, handling, invoicing, partners, support
from baywright.store.invoicing import INVOICE_PREFIX, LINE_PREFIX, Invoice


def _due_on(clock: Clock, terms: int | None) -> str | None:
    """The day the bill falls due, when the customer has terms recorded.

    A bill is due the day it is issued plus the terms agreed with that customer; with no
    terms recorded there is no due date, because a due date nobody agreed to is a claim,
    not a fact.
    """
    if terms is None:
        return None
    return (clock.now().date() + timedelta(days=terms)).isoformat()


def _customer_for(tx: Transaction, code: str) -> partners.Partner:
    """The partner this bill is addressed to, which has to be a customer."""
    if not code.strip():
        raise ConflictError("an invoice needs a customer", field="customer")
    found = partners.find_by_code(tx, code)
    if found is None:
        raise ConflictError("no partner has that code", customer=code)
    if not found.has_role(PartnerRole.CUSTOMER):
        raise ConflictError(
            "that partner is not a customer",
            customer=code,
            roles=[role.value for role in found.roles],
        )
    return found


def _refuse_an_impossible_issue(
    tx: Transaction,
    *,
    number: str,
    period_start: date,
    period_end: date,
    tax_basis_points: int,
) -> None:
    """Everything that has to be true before a bill may be written."""
    if not 0 <= tax_basis_points <= 10_000:
        raise ConflictError(
            "the tax rate has to be between 0 and 100 percent",
            tax_basis_points=tax_basis_points,
        )
    if period_end <= period_start:
        raise ConflictError(
            "the period has to end after it starts",
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
        )
    if invoicing.find_by_number(tx, number) is not None:
        raise ConflictError("an invoice already has that number", number=number)
    existing = tx.query_one(
        "SELECT number FROM invoice WHERE period_start = ? AND period_end = ?",
        (period_start.isoformat(), period_end.isoformat()),
    )
    if existing is not None:
        raise ConflictError(
            "this period is already invoiced",
            number=str(existing["number"]),
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
        )


def _sources_for(
    tx: Transaction, *, period_start: date, period_end: date
) -> list[tuple[str, str, Money, str]]:
    """Every charge the period produced, as (kind, id, amount, currency)."""
    storage = billing.charges(tx, period_start=period_start, period_end=period_end)
    handled = handling.charges(tx, period_start=period_start, period_end=period_end)
    sources = [("storage", charge.id, charge.amount, charge.currency) for charge in storage]
    sources += [("handling", charge.id, charge.amount, charge.currency) for charge in handled]
    if not sources:
        raise ConflictError(
            "there is nothing to invoice for this period",
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
            hint="run the storage and handling billing for this period first",
        )
    return sources


def _priced(
    sources: list[tuple[str, str, Money, str]], tax_basis_points: int
) -> tuple[str, Money, Money, Money]:
    """The subtotal, the tax on it and the total, all from the charges themselves."""
    currency = sources[0][3]
    subtotal = Money(sum(amount.cents for _, _, amount, _ in sources))
    tax = Money(subtotal.cents).scaled(
        numerator=tax_basis_points, denominator=10_000, rounding=Rounding.HALF_UP
    )
    return currency, subtotal, tax, Money(subtotal.cents + tax.cents)


def _write_lines(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    invoice_id: str,
    number: str,
    sources: list[tuple[str, str, Money, str]],
) -> None:
    """One stored line per charge, so every figure on the bill has a source."""
    for source, source_id, amount, _ in sources:
        support.audited_insert(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            table="invoice_line",
            prefix=LINE_PREFIX,
            values={
                "invoice_id": invoice_id,
                "source": source,
                "source_id": source_id,
                "amount_cents": amount.cents,
            },
            detail={"invoice": number, "source": source, "amount": amount.format()},
        )


def issue(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    period_start: date,
    period_end: date,
    tax_basis_points: int = 0,
    customer: str,
) -> Invoice:
    """Issue one invoice for a period, collecting the charges already stored.

    The bill names the customer it is addressed to: without one it is a number with a
    total, and the questions worth asking - what does this customer owe, what did they
    pay, what is late - cannot be answered at all.

    Tax is charged on the sum of the charges at the rate the operator gives, in
    basis points so a rate like 7.25% is exact. The subtotal, the rate and the tax
    are all kept on the row: a bill whose total cannot be recomputed from what it
    shows is a bill nobody can check.
    """
    payer = _customer_for(tx, customer)
    _refuse_an_impossible_issue(
        tx,
        number=number,
        period_start=period_start,
        period_end=period_end,
        tax_basis_points=tax_basis_points,
    )
    sources = _sources_for(tx, period_start=period_start, period_end=period_end)
    currency, subtotal, tax, total = _priced(sources, tax_basis_points)
    invoice_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice",
        prefix=INVOICE_PREFIX,
        values={
            "number": number,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "currency": currency,
            "subtotal_cents": subtotal.cents,
            "tax_basis_points": tax_basis_points,
            "tax_cents": tax.cents,
            "total_cents": total.cents,
            "issued_at": to_text(clock.now()),
            "customer_id": payer.id,
            "due_on": _due_on(clock, payer.payment_terms_days),
        },
        detail={
            "number": number,
            "customer": payer.code,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "subtotal": subtotal.format(),
            "tax_basis_points": tax_basis_points,
            "tax": tax.format(),
            "total": total.format(),
            "lines": len(sources),
        },
    )
    _write_lines(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        invoice_id=invoice_id,
        number=number,
        sources=sources,
    )
    return invoicing.require(tx, invoice_id)
