"""Credit notes against an invoice: what was taken back, and why.

A payment answers an invoice with money; a credit answers it by taking a charge
back - a rate that was wrong, a service that was not delivered, a goodwill
adjustment. The invoice itself is still issued once and never edited, so a credit is
its own dated row beside it, with the reason attached: "why is this invoice smaller
than the charges" is the question a credit note exists to answer, and a row without a
reason answers nothing.

A credit reverses service and its tax even after the payment has arrived.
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
from baywright.money import Money, Rounding
from baywright.store import actions, balance, invoicing, payments, support, warehouse, writeoff

CREDIT_PREFIX: Final[str] = "ivc"
# One page of invoices is what a credit walks; a bigger book wants a window.


@dataclass(frozen=True, slots=True)
class Credit:
    """One amount taken off one invoice, with the reason it was taken off."""

    id: str
    invoice_id: str
    invoice_number: str
    amount: Money
    currency: str
    reason: str
    credited_at: datetime
    tax: Money = Money(0)
    includes_tax: bool = True

    @property
    def net(self) -> Money:
        return Money(self.amount.cents - self.tax.cents)


def _to_credit(row: sqlite3.Row) -> Credit:
    return Credit(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        amount=Money(int(row["amount_cents"])),
        currency=str(row["currency"]),
        reason=str(row["reason"]),
        credited_at=from_text(str(row["credited_at"])),
        tax=Money(int(row["tax_cents"])),
        includes_tax=bool(row["includes_tax"]),
    )


def record_credit(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money,
    reason: str,
    on: date | None = None,
    includes_tax: bool = True,
    separate: bool = False,
) -> Credit:
    """Take an amount off an invoice, retaining the tax split.

    Money already given up on is reduced first: a customer who never paid in full is not
    owed cash because the bill became smaller.
    """
    invoice = invoicing.require_live(tx, number, purpose="nothing can be credited against it")
    if amount.cents <= 0:
        raise ConflictError(
            "a credit note has to be more than nothing",
            number=number,
            amount=amount.format(),
        )
    if not reason.strip():
        raise ConflictError(
            "a credit note needs a reason: it is the answer to why the bill is smaller",
            number=number,
        )
    offset = warehouse.offset_hours(tx)
    if on is not None and on < day_of(from_text(invoice.issued_at), offset_hours=offset):
        raise ConflictError(
            "a credit note cannot be dated before the invoice was issued",
            number=number,
            issued_on=day_of(from_text(invoice.issued_at), offset_hours=offset).isoformat(),
        )
    stamp = support.stamp_on(clock, on, offset_hours=offset, field="credited-on")
    if not separate:
        actions.check_repeat(
            tx, kind="credit", invoice=invoice, amount=amount, reason=reason, stamp=stamp
        )
    outstanding = balance.outstanding_of(tx, invoice.id)
    covered = balance.service(tx, invoice)
    base = covered.gross if includes_tax else covered.net
    tax = Money(0)
    if base.cents > 0:
        if includes_tax:
            tax = amount.scaled(covered.tax.cents, base.cents, rounding=Rounding.HALF_UP)
        else:
            remaining = Money(max(0, covered.net.cents - amount.cents))
            new_tax = remaining.scaled(invoice.tax_basis_points, 10000, rounding=Rounding.HALF_UP)
            tax = Money(max(0, covered.tax.cents - new_tax.cents))
    if not includes_tax:
        amount = amount + tax
    loss = balance.written_off_of(tx, invoice.id)
    restored = min(amount.cents, loss.cents)
    if amount.cents > covered.gross.cents:
        raise ConflictError(
            f"that is more than this invoice still owes: {outstanding.format()} is open",
            number=number,
            amount=amount.format(),
            outstanding=outstanding.format(),
            hint=f"only {covered.gross.format()} of service remains creditable",
        )
    if restored:
        # A credit dated before the loss reduces it from the day the loss was taken.
        latest = tx.query_one(
            "SELECT MAX(written_off_at) AS stamp FROM invoice_writeoff WHERE invoice_id = ?",
            (invoice.id,),
        )
        writeoff.restore(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            invoice=invoice,
            amount=Money(restored),
            reason=reason,
            stamp=max(stamp, str(latest["stamp"])) if latest else stamp,
        )
        outstanding += Money(restored)
    credit_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_credit",
        prefix=CREDIT_PREFIX,
        values={
            "invoice_id": invoice.id,
            "amount_cents": amount.cents,
            "currency": invoice.currency,
            "reason": reason.strip(),
            "tax_cents": tax.cents,
            "includes_tax": int(includes_tax),
            "credited_at": stamp,
        },
        detail={
            "number": number,
            "amount": amount.format(),
            "reason": reason.strip(),
            "outstanding_after": Money(outstanding.cents - amount.cents).format(),
        },
    )
    row = tx.query_one(
        "SELECT credit.*, invoice.number AS number FROM invoice_credit credit "
        "JOIN invoice ON invoice.id = credit.invoice_id WHERE credit.id = ?",
        (credit_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the credit note could not be read back", number=number)
    return _to_credit(row)


def credit_notes(
    tx: Transaction, *, number: str | None = None, limit: int | None = None, live_only: bool = False
) -> list[Credit]:
    """Credit notes newest first, optionally for one invoice."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT credit.*, invoice.number AS number FROM invoice_credit credit "
        "JOIN invoice ON invoice.id = credit.invoice_id "
        "WHERE (NOT ? OR invoice.voided_at IS NULL) AND (? IS NULL OR invoice.number = ?) "
        "ORDER BY credit.credited_at DESC, credit.id LIMIT ?",
        (
            live_only,
            number,
            number,
        ),
        limit=limit,
    )
    return [_to_credit(row) for row in rows]


def apply_credit(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    customer: str,
    amount: Money,
    reason: str,
    on: date | None = None,
    separate: bool = False,
) -> list[Credit]:
    """Take one credit note off a customer's open bills, oldest first.

    A credit is money owed back, and where it lands is the same question a payment asks, so
    it walks the same list: the customer's open bills, oldest first, each taking as much as
    it can. A disputed bill is skipped by that list, because a credit against a charge
    somebody is arguing about decides the argument before it is had.

    Whatever is left when the bills run out is refused rather than quietly dropped: a credit
    bigger than the open balance is either a mistake or a refund, and a refund is a payment
    out, which is a different command with a different record.
    """
    if amount.cents <= 0:
        raise ConflictError("a credit has to be more than nothing", cents=amount.cents)
    open_bills = payments.open_invoices_of(tx, customer=customer)
    if not open_bills:
        raise ConflictError("this customer owes nothing to take a credit off", customer=customer)
    written: list[Credit] = []
    left = amount.cents
    for invoice in open_bills:
        if left <= 0:
            break
        owed = balance.outstanding_of(tx, invoice.id).cents
        take = min(owed, left)
        if take <= 0:
            continue
        written.append(
            record_credit(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                number=invoice.number,
                amount=Money(take),
                reason=reason,
                on=on,
                separate=separate,
            )
        )
        left -= take
    if left > 0:
        raise ConflictError(
            "the credit is bigger than the open balance",
            customer=customer,
            left=Money(left).format(),
        )
    return written
