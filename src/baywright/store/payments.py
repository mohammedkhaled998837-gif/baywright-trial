"""Payments against an invoice: what has been paid, and what is still open.

An invoice is issued once and never edited, so money arriving is recorded beside
it rather than inside it. Each payment is its own dated row with its own
reference, which is what lets a customer's question be answered by the payment it
is about: the balance is the invoice's total minus the payments against it.

Two rules are worth stating because they are the ones a person gets wrong by hand:
a payment may not exceed what is still open, and a payment of nothing is not a
payment. Both are refused here rather than stored and reconciled later.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import Clock, day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, support, warehouse, writeoff

PAYMENT_PREFIX: Final[str] = "ivp"


@dataclass(frozen=True, slots=True)
class Payment:
    """One amount received against one invoice."""

    id: str
    invoice_id: str
    invoice_number: str
    amount: Money
    currency: str
    reference: str | None
    paid_at: datetime
    cancelled_at: str | None = None
    cancel_reason: str | None = None


def _to_payment(row: sqlite3.Row) -> Payment:
    fields = row.keys()
    return Payment(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        amount=Money(int(row["amount_cents"])),
        currency=str(row["currency"]),
        reference=None if row["reference"] is None else str(row["reference"]),
        paid_at=from_text(str(row["paid_at"])),
        cancelled_at=row["cancelled_at"] if "cancelled_at" in fields else None,
        cancel_reason=row["cancel_reason"] if "cancel_reason" in fields else None,
    )


def duplicate(tx: Transaction, customer: str | None, reference: str | None) -> str | None:
    if not reference or not reference.strip():
        return None
    row = tx.query_one(
        """SELECT p.paid_at,i.number FROM active_payment p
        JOIN invoice i ON i.id=p.invoice_id LEFT JOIN partner c ON c.id=i.customer_id
        WHERE c.code IS ? AND trim(p.reference)=? ORDER BY p.paid_at,i.number LIMIT 1""",
        (customer, reference.strip()),
    )
    if row is None:
        return None
    day = day_of(from_text(row["paid_at"]), offset_hours=warehouse.offset_hours(tx))
    return (
        f"reference {reference} already recorded on {day} for {row['number']}. "
        "Use --separate for a separate payment"
    )


def check_reference(tx: Transaction, customer: str | None, reference: str | None) -> None:
    problem = duplicate(tx, customer, reference)
    if problem:
        raise ConflictError(problem)


def pay(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money,
    reference: str | None = None,
    on: date | None = None,
    separate: bool = False,
    recover: bool = False,
) -> Payment:
    """Record one payment against an invoice, refusing more than is still open.

    ``on`` is the day the money actually arrived, which may be earlier than today: a
    bank transfer is entered on the day someone sees it, and a payment dated to the day
    it landed is what makes the statement match the bank.
    """
    invoice = invoicing.require_live(tx, number, purpose="nothing can be paid against it")
    if amount.cents <= 0:
        raise ConflictError(
            "a payment has to be more than nothing",
            number=number,
            amount=amount.format(),
        )
    if not separate:
        check_reference(tx, invoice.customer_code, reference)
    offset = warehouse.offset_hours(tx)
    if on is not None and on < day_of(from_text(invoice.issued_at), offset_hours=offset):
        raise ConflictError(
            "a payment cannot be dated before the invoice was issued",
            number=number,
            issued_on=day_of(from_text(invoice.issued_at), offset_hours=offset).isoformat(),
        )
    outstanding = balance.outstanding_of(tx, invoice.id)
    stamp = support.stamp_on(clock, on, offset_hours=offset, field="paid-on")
    if not recover and amount.cents > outstanding.cents:
        raise ConflictError(
            f"that is more than this invoice still owes: {outstanding.format()} is open",
            number=number,
            amount=amount.format(),
            outstanding=outstanding.format(),
            hint="use invoice pay --recover for money previously written off"
            if balance.written_off_of(tx, invoice.id).cents
            else "pay the open balance, or correct the invoice with a credit note",
        )
    payment_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_payment",
        prefix=PAYMENT_PREFIX,
        values={
            "invoice_id": invoice.id,
            "amount_cents": amount.cents,
            "currency": invoice.currency,
            "reference": reference,
            "paid_at": stamp,
        },
        detail={
            "number": number,
            "amount": amount.format(),
            "outstanding_after": (outstanding if recover else outstanding - amount).format(),
            "recovery": recover,
        },
    )
    if recover:
        writeoff.restore(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            invoice=invoice,
            amount=amount,
            reason=f"debt recovered by payment {payment_id}",
            stamp=stamp,
            payment_id=payment_id,
        )
    row = tx.query_one(
        "SELECT payment.*, invoice.number AS number FROM invoice_payment payment "
        "JOIN invoice ON invoice.id = payment.invoice_id WHERE payment.id = ?",
        (payment_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the payment could not be read back", number=number)
    return _to_payment(row)


def payments(
    tx: Transaction,
    *,
    number: str | None = None,
    limit: int | None = None,
    include_cancelled: bool = False,
) -> list[Payment]:
    """Payments newest first, optionally for one invoice."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT payment.*, invoice.number AS number, a.occurred_at AS cancelled_at, "
        "a.reason AS cancel_reason FROM invoice_payment payment "
        "JOIN invoice ON invoice.id = payment.invoice_id "
        "LEFT JOIN invoice_action a ON a.payment_id=payment.id "
        "WHERE (? OR a.id IS NULL) AND (? IS NULL OR invoice.number = ?) "
        "ORDER BY payment.paid_at DESC, payment.id LIMIT ?",
        (
            include_cancelled,
            number,
            number,
        ),
        limit=limit,
    )
    return [_to_payment(row) for row in rows]


def last_for_customer(tx: Transaction, *, customer: str) -> date | None:
    """The day money last arrived from this customer, if it ever did."""
    row = tx.query_one(
        "SELECT MAX(payment.paid_at) AS last_paid FROM active_payment payment "
        "JOIN invoice ON invoice.id = payment.invoice_id "
        "JOIN partner ON partner.id = invoice.customer_id WHERE partner.code = ?",
        (customer,),
    )
    if row is None or row["last_paid"] is None:
        return None
    return day_of(from_text(str(row["last_paid"])), offset_hours=warehouse.offset_hours(tx))


def disputed_of(
    tx: Transaction, *, customer: str, limit: int | None = None
) -> list[invoicing.Invoice]:
    """The customer's open bills left out of a settlement because they are disputed.

    Naming them is the point: a transfer that silently skips a bill looks like a bug to the
    person who sent it, and the answer - "that one is being argued about" - is one line.
    """
    return [
        invoice
        for invoice in invoicing.list_invoices(tx, limit=limit)
        if invoice.customer_code == customer
        and invoice.voided_at is None
        and invoice.disputed_at is not None
        and balance.outstanding_of(tx, invoice.id).cents > 0
    ]


def open_invoices_of(
    tx: Transaction, *, customer: str, limit: int | None = None
) -> list[invoicing.Invoice]:
    """The customer's invoices that still owe money, oldest first.

    Oldest first is not a preference: it is how a payment is applied when nobody says
    otherwise, because the oldest debt is the one being chased. A disputed bill is left
    out: the customer says it is wrong, so paying it out of a transfer would settle an
    argument nobody has had yet.
    """
    found: list[invoicing.Invoice] = []
    for invoice in invoicing.list_invoices(tx, limit=limit):
        if invoice.customer_code != customer or invoice.voided_at is not None:
            continue
        if invoice.disputed_at is not None:
            continue
        if balance.outstanding_of(tx, invoice.id).cents > 0:
            found.append(invoice)
    return sorted(found, key=lambda invoice: (invoice.issued_at, invoice.number))


def settle(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    customer: str,
    amount: Money,
    reference: str | None = None,
    on: date | None = None,
    separate: bool = False,
) -> list[Payment]:
    """Apply one payment across a customer's open invoices, oldest first.

    A customer sends one transfer for three bills and the operator should not have to
    guess which ones it was for. The money goes to the oldest debt first, one payment row
    per invoice, so the statement and the ledger show what actually happened rather than
    a lump that has to be re-explained later. More than the customer owes is refused
    before anything is written: a payment bigger than the debt is a question for the
    customer, not a row in the books.
    """
    if amount.cents <= 0:
        raise ConflictError("a payment has to be more than nothing", amount=amount.format())
    if not separate:
        check_reference(tx, customer, reference)
    open_invoices = open_invoices_of(tx, customer=customer)
    open_total = sum(balance.outstanding_of(tx, invoice.id).cents for invoice in open_invoices)
    if not open_invoices:
        raise ConflictError("this customer owes nothing", customer=customer)
    if amount.cents > open_total:
        raise ConflictError(
            f"that is more than this customer owes: {Money(open_total).format()} is open",
            customer=customer,
            amount=amount.format(),
            outstanding=Money(open_total).format(),
            hint="pay the open balance, or record the payment against one invoice",
        )
    left = amount.cents
    applied: list[Payment] = []
    for invoice in open_invoices:
        if left <= 0:
            break
        owed = balance.outstanding_of(tx, invoice.id).cents
        portion = Money(min(left, owed))
        applied.append(
            pay(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                number=invoice.number,
                amount=portion,
                reference=reference,
                on=on,
                separate=True,
            )
        )
        left -= portion.cents
    return applied


def plan_settlement(tx: Transaction, *, customer: str, amount: Money) -> list[tuple[str, Money]]:
    """How a payment would be split, without writing anything.

    The same walk the real settlement does, over the same invoices in the same order, so
    an operator can see what a transfer would do before it does it - and a mistake costs a
    second look rather than a correction in the books.
    """
    if amount.cents <= 0:
        raise ConflictError("a payment has to be more than nothing", amount=amount.format())
    open_invoices = open_invoices_of(tx, customer=customer)
    if not open_invoices:
        raise ConflictError("this customer owes nothing", customer=customer)
    total = sum(balance.outstanding_of(tx, invoice.id).cents for invoice in open_invoices)
    if amount.cents > total:
        raise ConflictError(
            f"that is more than this customer owes: {Money(total).format()} is open",
            customer=customer,
            amount=amount.format(),
            outstanding=Money(total).format(),
        )
    left = amount.cents
    plan: list[tuple[str, Money]] = []
    for invoice in open_invoices:
        if left <= 0:
            break
        owed = balance.outstanding_of(tx, invoice.id).cents
        portion = Money(min(left, owed))
        plan.append((invoice.number, portion))
        left -= portion.cents
    return plan
