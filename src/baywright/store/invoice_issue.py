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

import shlex
from datetime import date, timedelta

from baywright.clock import Clock, local_date, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.spec.enums import PartnerRole
from baywright.store import invoicing, partners, support, tariff, warehouse
from baywright.store.invoicing import INVOICE_PREFIX, LINE_PREFIX, Invoice


def _due_on(tx: Transaction, clock: Clock, terms: int | None) -> str | None:
    """The day the bill falls due, when the customer has terms recorded.

    A bill is due the day it is issued plus the terms agreed with that customer; with no
    terms recorded there is no due date, because a due date nobody agreed to is a claim,
    not a fact.
    """
    if terms is None:
        return None
    return (
        local_date(clock, offset_hours=warehouse.offset_hours(tx)) + timedelta(days=terms)
    ).isoformat()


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
    payer: partners.Partner,
    supplement: bool,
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
        "SELECT number FROM invoice WHERE voided_at IS NULL "
        "AND period_start = ? AND period_end = ? AND customer_id = ?",
        (period_start.isoformat(), period_end.isoformat(), payer.id),
    )
    if existing is not None and not supplement:
        tax = f" --tax-percent {Money(tax_basis_points).format()}" if tax_basis_points else ""
        command = (
            f"bay invoice issue --number {shlex.quote(number)} "
            f"--customer {shlex.quote(payer.code)} "
            f"--from {period_start} --to {period_end}{tax} --supplement"
        )
        raise ConflictError(
            "this period is already invoiced",
            hint=f"To replace it, run invoice void {existing['number']} --reason REASON first. "
            f"For additional charges use {command}",
            number=str(existing["number"]),
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
        )


def _sources_for(
    tx: Transaction, *, period_start: date, period_end: date, customer_id: str
) -> list[tuple[str, str, Money, str]]:
    """The customer's storage and the handling of its own receipts and shipments."""
    # The old invoice key covered a whole period. A shipment may already appear
    # on a legacy bill even when that bill was issued to a different customer.
    rows = tx.query_all(
        """
        WITH charges AS (
            SELECT 'storage' AS source, id, amount_cents, currency,
                   location_id AS kind, item_id AS reference
            FROM storage_charge
            WHERE owner_id = ? AND period_start = ? AND period_end = ?
            UNION ALL
            SELECT 'handling', h.id, h.amount_cents, h.currency, h.document_kind, h.reference_id
            FROM handling_charge h
            LEFT JOIN receipt r ON h.document_kind = 'receipt' AND r.id = h.reference_id
            LEFT JOIN outbound_order o ON h.document_kind = 'shipment' AND o.id = h.reference_id
            WHERE COALESCE(r.customer_id, o.customer_id) = ?
                AND h.period_start = ? AND h.period_end = ?
        )
        SELECT source, id, amount_cents, currency FROM charges c
        WHERE NOT EXISTS (
            SELECT 1 FROM invoice_line l JOIN invoice i ON i.id=l.invoice_id
            WHERE i.voided_at IS NULL AND l.source = c.source AND l.source_id = c.id
        )
        ORDER BY source DESC, kind, reference, id
        """,
        (customer_id, period_start.isoformat(), period_end.isoformat()) * 2,
    )
    sources = [
        (str(row["source"]), str(row["id"]), Money(int(row["amount_cents"])), str(row["currency"]))
        for row in rows
    ]
    if not sources:
        raise ConflictError(
            "there is nothing to invoice for this period",
            period_start=period_start.isoformat(),
            period_end=period_end.isoformat(),
            hint=" | ".join(tariff.not_run(tx, period_start, period_end))
            or "check report unbilled for missing rates or owners",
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
    supplement: bool = False,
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
        payer=payer,
        supplement=supplement,
    )
    sources = _sources_for(
        tx, period_start=period_start, period_end=period_end, customer_id=payer.id
    )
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
            "due_on": _due_on(tx, clock, payer.payment_terms_days),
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
