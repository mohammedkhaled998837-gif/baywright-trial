"""The invoice commands that move money: payments, credits, write-offs, void, statement.

Issuing a bill and reading it back live in :mod:`baywright.cli.commands.invoice`; this
module holds the commands that change what a bill owes. They share one rule with the
rest of the system - every figure comes from ``store/balance.py`` and the stores that
write the rows behind it - so a payment, a credit and a write-off can never disagree
about what is open.

The group object is imported from the invoice module rather than declared again, so the
two files register their commands on one ``bay invoice`` and the help reads as one list.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.invoice import invoice_dict, invoice_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LIMIT_OPTION, SEPARATE_ENTRY
from baywright.cli.render import emit_csv, emit_json, emit_line, emit_records, render_table
from baywright.cli.render.statement import STATEMENT_HEADERS, entry_dict, entry_row
from baywright.money import Money
from baywright.store import (
    actions,
    balance,
    credit_notes,
    invoicing,
    ledger,
    payments,
    reminders,
    writeoff,
)

PAYMENT_HEADERS = (
    "INVOICE",
    "PAID AT",
    "AMOUNT",
    "CURRENCY",
    "REFERENCE",
    "ID",
    "CANCELLED",
    "REASON",
)
CREDIT_HEADERS = ("INVOICE", "CREDITED AT", "AMOUNT", "CURRENCY", "REASON", "TAX", "INPUT")
WRITEOFF_HEADERS = ("INVOICE", "WRITTEN OFF AT", "AMOUNT", "CURRENCY", "REASON")


def payment_dict(payment: payments.Payment) -> dict[str, object]:
    """One payment as a JSON-ready mapping."""
    return {
        "invoice": payment.invoice_number,
        "amount": payment.amount.format(),
        "currency": payment.currency,
        "reference": payment.reference,
        "paid_at": payment.paid_at.isoformat(),
        "id": payment.id,
        "cancelled_at": payment.cancelled_at,
        "cancel_reason": payment.cancel_reason,
    }


def payment_row(payment: payments.Payment) -> list[str]:
    """One payment as a table row."""
    return [
        payment.invoice_number,
        payment.paid_at.isoformat(),
        payment.amount.format(),
        payment.currency,
        payment.reference or "",
        payment.id,
        payment.cancelled_at or "",
        payment.cancel_reason or "",
    ]


@invoice_group.command("pay")
@click.argument("number")
@click.option("--amount", "amount_text", required=True, help="Amount received, for example 120.50.")
@click.option("--reference", default=None, help="Bank reference or note kept with the payment.")
@click.option(
    "--separate", is_flag=True, help="Confirm a separate payment with the same reference."
)
@click.option("--paid-on", "paid_on", default=None, help="Day the money arrived, YYYY-MM-DD.")
@click.option("--recover", is_flag=True, help="Recover this amount from a previous write-off.")
@click.pass_obj
def pay_command(
    app: AppContext,
    number: str,
    amount_text: str,
    reference: str | None,
    paid_on: str | None,
    separate: bool,
    recover: bool,
) -> int:
    """Record money received against an invoice, on the day it arrived."""
    payment = app.write(
        payments.pay,
        recover=recover,
        number=number,
        amount=Money.parse(amount_text, field="amount"),
        reference=reference,
        separate=separate,
        on=None if paid_on is None else day_from_text(paid_on, field="paid-on"),
    )
    outstanding = app.read(balance.outstanding_of, invoice_id=payment.invoice_id)
    if app.json_output:
        emit_json(
            {
                "invoice": payment.invoice_number,
                "recovered": payment.amount.format() if recover else "0.00",
                "amount": payment.amount.format(),
                "currency": payment.currency,
                "reference": payment.reference,
                "paid_at": payment.paid_at.isoformat(),
                "id": payment.id,
                "cancelled_at": payment.cancelled_at,
                "cancel_reason": payment.cancel_reason,
                "outstanding": outstanding.format(),
            }
        )
        return 0
    emit_line(
        ("debt recovered, " if recover else "")
        + f"payment of {payment.amount.format()} {payment.currency} against "
        f"{payment.invoice_number}, {outstanding.format()} still open, ID {payment.id}"
    )
    return 0


@invoice_group.command("settle")
@click.option("--customer", required=True, help="Partner code the money came from.")
@click.option("--amount", "amount_text", required=True, help="Amount received, for example 500.00.")
@click.option("--reference", default=None, help="Bank reference or note kept with every payment.")
@click.option(
    "--separate", is_flag=True, help="Confirm a separate payment with the same reference."
)
@click.option("--paid-on", "paid_on", default=None, help="Day the money arrived, YYYY-MM-DD.")
@click.option("--dry-run", "dry_run", is_flag=True, help="Show the split, write nothing.")
@click.pass_obj
def settle_command(
    app: AppContext,
    customer: str,
    amount_text: str,
    reference: str | None,
    paid_on: str | None,
    dry_run: bool,
    separate: bool,
) -> int:
    """Apply one payment across a customer's open invoices, oldest first."""
    on = None if paid_on is None else day_from_text(paid_on, field="paid-on")
    if dry_run:
        if not separate:
            payments.check_reference(app.require_database().read(), customer, reference)
        return _settle_plan(app, customer, Money.parse(amount_text, field="amount"))
    database = app.require_database()
    if not payments.open_invoices_of(database.read(), customer=customer):
        disputed = payments.disputed_of(database.read(), customer=customer)
        if disputed:
            names = ", ".join(invoice.number for invoice in disputed)
            emit_line(f"nothing to settle: every open bill for {customer} is disputed ({names})")
            return 1
    applied = app.write(
        payments.settle,
        customer=customer,
        amount=Money.parse(amount_text, field="amount"),
        reference=reference,
        separate=separate,
        on=on,
    )
    if app.json_output:
        emit_json(
            {
                "customer": customer,
                "reference": reference,
                "applied": [
                    {
                        "id": payment.id,
                        "invoice": payment.invoice_number,
                        "amount": payment.amount.format(),
                        "currency": payment.currency,
                    }
                    for payment in applied
                ],
                "count": len(applied),
            }
        )
        return 0
    rows = [
        [payment.invoice_number, payment.amount.format(), payment.currency] for payment in applied
    ]
    emit_line(render_table(("INVOICE", "APPLIED", "CURRENCY"), rows))
    emit_line(
        f"{sum(payment.amount.cents for payment in applied) / 100:.2f} applied "
        f"across {len(applied)} invoices for {customer}"
    )
    disputed = payments.disputed_of(app.require_database().read(), customer=customer)
    if disputed:
        names = ", ".join(invoice.number for invoice in disputed)
        emit_line(f"left alone because they are disputed: {names}")
    return 0


def _settle_plan(app: AppContext, customer: str, amount: Money) -> int:
    """Show how a payment would be split without writing a row."""
    database = app.require_database()
    plan = payments.plan_settlement(database.read(), customer=customer, amount=amount)
    if app.json_output:
        emit_json(
            {
                "customer": customer,
                "amount": amount.format(),
                "planned": [
                    {"invoice": number, "amount": portion.format()} for number, portion in plan
                ],
            }
        )
        return 0
    rows = [[number, portion.format()] for number, portion in plan]
    emit_line(render_table(("INVOICE", "WOULD APPLY"), rows))
    emit_line(f"nothing written; {len(plan)} invoices would be settled for {customer}")
    return 0


@invoice_group.command("payments")
@click.argument("number", required=False)
@LIMIT_OPTION
@click.pass_obj
def payments_command(app: AppContext, number: str | None, limit: int) -> int:
    """List the payments received, newest first, optionally for one invoice."""
    database = app.require_database()
    found = payments.payments(database.read(), number=number, limit=limit, include_cancelled=True)
    emit_records(
        app,
        found,
        key="payments",
        headers=PAYMENT_HEADERS,
        row=payment_row,
        as_dict=payment_dict,
        empty="no payments",
    )
    return 0


def credit_dict(credit: credit_notes.Credit) -> dict[str, object]:
    """One credit note as a JSON-ready mapping."""
    return {
        "invoice": credit.invoice_number,
        "amount": credit.amount.format(),
        "currency": credit.currency,
        "reason": credit.reason,
        "credited_at": credit.credited_at.isoformat(),
        "tax": credit.tax.format(),
        "net": Money(credit.amount.cents - credit.tax.cents).format(),
        "includes_tax": credit.includes_tax,
    }


def credit_row(credit: credit_notes.Credit) -> list[str]:
    """One credit note as a table row."""
    return [
        credit.invoice_number,
        credit.credited_at.isoformat(),
        credit.amount.format(),
        credit.currency,
        credit.reason,
        credit.tax.format(),
        "including tax" if credit.includes_tax else "excluding tax",
    ]


@invoice_group.command("credit")
@click.argument("number")
@click.option("--amount", "amount_text", required=True, help="Amount taken off, for example 20.00.")
@click.option("--reason", required=True, help="Why the charge is being taken back.")
@click.option(
    "--includes-tax/--excludes-tax", default=True, help="The amount includes tax by default."
)
@click.option("--credited-on", "credited_on", default=None, help="Day of the credit, YYYY-MM-DD.")
@SEPARATE_ENTRY
@click.pass_obj
def credit_command(
    app: AppContext,
    number: str,
    amount_text: str,
    reason: str,
    credited_on: str | None,
    includes_tax: bool,
    separate: bool,
) -> int:
    """Take an amount off an invoice, recording why and on which day."""
    credit = app.write(
        credit_notes.record_credit,
        includes_tax=includes_tax,
        separate=separate,
        number=number,
        amount=Money.parse(amount_text, field="amount"),
        reason=reason,
        on=None if credited_on is None else day_from_text(credited_on, field="credited-on"),
    )
    outstanding = app.read(balance.outstanding_of, invoice_id=credit.invoice_id)
    held = app.read(balance.held_of, invoice_id=credit.invoice_id)
    if app.json_output:
        emit_json(
            {
                **credit_dict(credit),
                "outstanding": outstanding.format(),
                "held_money": held.format(),
            }
        )
        return 0
    emit_line(
        f"credit of {credit.amount.format()} {credit.currency} against "
        f"{credit.invoice_number} including {credit.tax.format()} tax for {credit.reason}, "
        f"{outstanding.format()} still open"
    )
    if held.cents:
        emit_line(f"held money {held.format()}")
    return 0


@invoice_group.command("credits")
@click.argument("number", required=False)
@LIMIT_OPTION
@click.pass_obj
def credits_command(app: AppContext, number: str | None, limit: int) -> int:
    """List the credit notes, newest first, optionally for one invoice."""
    database = app.require_database()
    found = credit_notes.credit_notes(database.read(), number=number, limit=limit)
    emit_records(
        app,
        found,
        key="credits",
        headers=CREDIT_HEADERS,
        row=credit_row,
        as_dict=credit_dict,
        empty="no credits",
    )
    return 0


def writeoff_dict(entry: writeoff.WriteOff) -> dict[str, object]:
    """One write-off as a JSON-ready mapping."""
    return {
        "invoice": entry.invoice_number,
        "amount": entry.amount.format(),
        "currency": entry.currency,
        "reason": entry.reason,
        "written_off_at": entry.written_off_at.isoformat(),
    }


def writeoff_row(entry: writeoff.WriteOff) -> list[str]:
    """One write-off as a table row."""
    return [
        entry.invoice_number,
        entry.written_off_at.isoformat(),
        entry.amount.format(),
        entry.currency,
        entry.reason,
    ]


@invoice_group.command("void")
@click.argument("number")
@click.option("--reason", required=True, help="Why the bill is wrong.")
@click.option(
    "--replace", is_flag=True, help="Supersede service corrections when reissuing the bill."
)
@click.pass_obj
def void_command(app: AppContext, number: str, reason: str, replace: bool) -> int:
    """Mark an invoice void, keeping the number and recording why."""
    owed = app.read(lambda tx: balance.amounts(tx, invoicing.require_by_number(tx, number)).open)
    invoice = app.write(invoicing.void, number=number, reason=reason, replace=replace)
    if app.json_output:
        emit_json(
            {
                **invoice_dict(invoice),
                "voided_at": invoice.voided_at,
                "open_before_void": owed.format(),
                "void_reason": invoice.void_reason,
            }
        )
        return 0
    emit_line(
        f"invoice {invoice.number} void for {invoice.void_reason}; "
        f"{owed.format()} {invoice.currency} no longer owed"
    )
    return 0


@invoice_group.command("remind")
@click.argument("number")
@click.option("--note", default=None, help="What was said, or how it was sent.")
@click.pass_obj
def remind_command(app: AppContext, number: str, note: str | None) -> int:
    """Record that a reminder went out about this invoice."""
    reminder = app.write(reminders.remind, number=number, note=note)
    if app.json_output:
        emit_json(
            {
                "invoice": reminder.invoice_number,
                "sent_at": reminder.sent_at.isoformat(),
                "note": reminder.note,
            }
        )
        return 0
    emit_line(
        f"reminder recorded for {reminder.invoice_number}"
        + (f": {reminder.note}" if reminder.note else "")
    )
    return 0


@invoice_group.command("reminders")
@click.argument("number", required=False)
@LIMIT_OPTION
@click.pass_obj
def reminders_command(app: AppContext, number: str | None, limit: int) -> int:
    """List the reminders sent, newest first, optionally for one invoice."""
    database = app.require_database()
    found = reminders.reminders(database.read(), number=number, limit=limit)
    emit_records(
        app,
        found,
        key="reminders",
        headers=("INVOICE", "SENT AT", "NOTE"),
        row=lambda reminder: [
            reminder.invoice_number,
            reminder.sent_at.isoformat(),
            reminder.note or "",
        ],
        as_dict=lambda reminder: {
            "invoice": reminder.invoice_number,
            "sent_at": reminder.sent_at.isoformat(),
            "note": reminder.note,
        },
        empty="no reminders",
    )
    return 0


@invoice_group.command("dispute")
@click.argument("number")
@click.option("--reason", required=True, help="What the customer says is wrong.")
@click.pass_obj
def dispute_command(app: AppContext, number: str, reason: str) -> int:
    """Record that the customer is arguing about this bill."""
    invoice = app.write(invoicing.dispute, number=number, reason=reason)
    if app.json_output:
        emit_json(
            {
                **invoice_dict(invoice),
                "disputed_at": invoice.disputed_at,
                "dispute_reason": invoice.dispute_reason,
            }
        )
        return 0
    emit_line(f"invoice {invoice.number} disputed: {invoice.dispute_reason}")
    return 0


@invoice_group.command("resolve")
@click.argument("number")
@click.pass_obj
def resolve_command(app: AppContext, number: str) -> int:
    """Close a dispute once it has been settled."""
    invoice = app.write(invoicing.resolve, number=number)
    if app.json_output:
        emit_json({**invoice_dict(invoice), "disputed_at": invoice.disputed_at})
        return 0
    emit_line(f"invoice {invoice.number} is no longer disputed")
    return 0


@invoice_group.command("write-off")
@click.argument("number")
@click.option("--reason", required=True, help="Why the money will not be collected.")
@click.option(
    "--written-off-on",
    "--on",
    "written_off_on",
    default=None,
    help="Day of the write-off or reversal.",
)
@click.option("--reverse", is_flag=True, help="Restore a loss without recording a payment.")
@click.option("--amount", default=None, help="Amount to reverse. Default: all remaining loss.")
@click.pass_obj
def write_off_command(
    app: AppContext,
    number: str,
    reason: str,
    written_off_on: str | None,
    reverse: bool,
    amount: str | None,
) -> int:
    """Give up on what an invoice still owes, recording why and on which day."""
    if reverse:
        restored = app.write(
            writeoff.reverse,
            number=number,
            reason=reason,
            on=None if written_off_on is None else day_from_text(written_off_on, field="on"),
            amount=None if amount is None else Money.parse(amount, field="amount"),
        )
        invoice = app.read(lambda tx: invoicing.require_by_number(tx, number))
        totals = app.read(balance.amounts, invoice=invoice)
        if app.json_output:
            emit_json(
                {
                    "invoice": number,
                    "restored": restored.format(),
                    "reason": reason,
                    "written_off": totals.written_off.format(),
                    "outstanding": totals.open.format(),
                }
            )
        else:
            emit_line(f"restored {restored.format()} on {number}, {totals.open.format()} now open")
        return 0
    if amount is not None:
        raise click.UsageError("--amount is only for --reverse")
    entry = app.write(
        writeoff.record_writeoff,
        number=number,
        reason=reason,
        on=None
        if written_off_on is None
        else day_from_text(written_off_on, field="written-off-on"),
    )
    outstanding = app.read(balance.outstanding_of, invoice_id=entry.invoice_id)
    if app.json_output:
        emit_json({**writeoff_dict(entry), "outstanding": outstanding.format()})
        return 0
    emit_line(
        f"wrote off {entry.amount.format()} {entry.currency} on {entry.invoice_number} "
        f"for {entry.reason}, {outstanding.format()} still open"
    )
    return 0


@invoice_group.command("write-offs")
@click.argument("number", required=False)
@LIMIT_OPTION
@click.pass_obj
def write_offs_command(app: AppContext, number: str | None, limit: int) -> int:
    """List the write-offs, newest first, optionally for one invoice."""
    database = app.require_database()
    found = writeoff.writeoffs(database.read(), number=number, limit=limit, history=True)
    emit_records(
        app,
        found,
        key="write_offs",
        headers=WRITEOFF_HEADERS,
        row=writeoff_row,
        as_dict=writeoff_dict,
        empty="no write-offs",
    )
    return 0


@invoice_group.command("statement")
@click.argument("number")
@CSV_OPTION
@click.pass_obj
def statement_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """Show one invoice as a ledger: every movement of its balance, in order."""
    database = app.require_database()
    invoice = invoicing.require_by_number(database.read(), number)
    entries = ledger.statement(database.read(), number=number)
    total = balance.amounts(database.read(), invoice)
    if csv_target is not None:
        return emit_csv(
            headers=STATEMENT_HEADERS,
            rows=[entry_row(entry) for entry in entries],
            target=csv_target,
            label="statement lines",
        )
    if app.json_output:
        emit_json(
            {
                "number": invoice.number,
                "customer": invoice.customer_code,
                "currency": invoice.currency,
                "total": invoice.total.format(),
                "entries": [entry_dict(entry, invoice.currency) for entry in entries],
                "outstanding": total.open.format(),
                "held_money": total.held_money.format(),
                "count": len(entries),
            }
        )
        return 0
    if total.held_money.cents:
        emit_line(f"held money {total.held_money.format()}")
    rows = [entry_row(entry) for entry in entries]
    emit_line(render_table(STATEMENT_HEADERS, rows))
    emit_line(
        f"invoice {invoice.number} for {invoice.customer_code}: "
        f"{total.open.format()} {invoice.currency} still open"
    )
    return 0


def _action(app: AppContext, entry: actions.Action) -> int:
    invoice = app.read(lambda tx: invoicing.require_by_number(tx, entry.number))
    owed = app.read(balance.outstanding_of, invoice_id=invoice.id)
    if app.json_output:
        emit_json(
            {
                "invoice": entry.number,
                "id": entry.id,
                "kind": entry.kind,
                "amount": entry.amount.format(),
                "at": entry.at,
                "reason": entry.reason,
                "outstanding": owed.format(),
                "held_money": app.read(balance.held_of, invoice_id=invoice.id).format(),
            }
        )
    else:
        emit_line(
            f"{entry.kind} {entry.id} on {entry.number} for {entry.amount.format()}, "
            f"balance {owed.format()}"
        )
    return 0


@invoice_group.command("cancel")
@click.argument("entry")
@click.option("--reason", required=True)
@click.option("--on", "--cancelled-on", "on", default=None)
@click.pass_obj
def cancel_command(app: AppContext, entry: str, reason: str, on: str | None) -> int:
    """Cancel a payment, refund or application by ID, preserving the original entry."""
    return _action(
        app,
        app.write(
            actions.cancel,
            entry=entry,
            reason=reason,
            on=None if on is None else day_from_text(on, field="on"),
        ),
    )


@invoice_group.command("refund")
@click.argument("number")
@click.option("--amount", required=True)
@click.option("--reason", default="money returned")
@click.option("--on", "--refunded-on", "on", default=None)
@SEPARATE_ENTRY
@click.pass_obj
def refund_command(
    app: AppContext, number: str, amount: str, reason: str, on: str | None, separate: bool
) -> int:
    """Return money held on a bill."""
    return _action(
        app,
        app.write(
            actions.spend,
            number=number,
            separate=separate,
            amount=Money.parse(amount, field="amount"),
            reason=reason,
            on=None if on is None else day_from_text(on, field="on"),
        ),
    )


@invoice_group.command("apply")
@click.argument("number")
@click.option("--to", "target", required=True)
@click.option("--amount", required=True)
@click.pass_obj
def apply_command(app: AppContext, number: str, target: str, amount: str) -> int:
    """Apply money held on this bill to another bill for the customer."""
    return _action(
        app,
        app.write(
            actions.spend,
            number=number,
            target=target,
            amount=Money.parse(amount, field="amount"),
            reason=f"from {number} to {target}",
        ),
    )
