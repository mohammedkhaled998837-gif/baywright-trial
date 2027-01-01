"""The invoice commands that add a charge after the bill was issued, and list them.

An invoice is issued once and never edited, so these are the only way money can be added
to one afterwards. They live in their own module because the money commands in
:mod:`baywright.cli.commands.invoice_money` already fill a page; the group object is
imported from the invoice module so the commands appear under ``bay invoice`` with the
rest.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.invoice import invoice_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LIMIT_OPTION, SEPARATE_ENTRY
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import Money
from baywright.store import balance, credit_notes, fees, late_fees, overdue, writeoff

FEE_HEADERS = ("INVOICE", "CHARGED ON", "AMOUNT", "CURRENCY", "REASON")
LATE_FEE_HEADERS = ("INVOICE", "CUSTOMER", "OPEN", "DAYS LATE", "FEE")


def fee_dict(fee: fees.Fee) -> dict[str, object]:
    """One fee as a JSON-ready mapping."""
    return {
        "invoice": fee.invoice_number,
        "charged_on": fee.charged_on.isoformat(),
        "amount": fee.amount.format(),
        "net": fee.net.format(),
        "tax": fee.tax.format(),
        "taxed": fee.taxable,
        "id": fee.id,
        "currency": fee.currency,
        "reason": fee.reason,
    }


def _tax_label(fee: fees.Fee) -> str:
    return f"taxed, net {fee.net.format()}, tax {fee.tax.format()}" if fee.taxable else "untaxed"


def fee_row(fee: fees.Fee) -> list[str]:
    """One fee as a table row."""
    return [
        fee.invoice_number,
        fee.charged_on.isoformat(),
        fee.amount.format(),
        fee.currency,
        fee.reason,
    ]


@invoice_group.command("fee")
@click.argument("number")
@click.option("--amount", "amount_text", required=True, help="Charge to add, for example 25.00.")
@click.option("--reason", required=True, help="What the charge is for, kept with it.")
@click.option("--charged-on", "charged_on", default=None, help="Day of the charge, YYYY-MM-DD.")
@click.option(
    "--taxed/--untaxed",
    default=False,
    help="Add the invoice tax rate to the amount. Default: untaxed.",
)
@click.pass_obj
def fee_command(
    app: AppContext, number: str, amount_text: str, reason: str, charged_on: str | None, taxed: bool
) -> int:
    """Add a charge to an invoice after it was issued, and say what it is for."""
    fee = app.write(
        fees.charge,
        taxable=taxed,
        number=number,
        amount=Money.parse(amount_text, field="amount"),
        reason=reason,
        charged_on=None if charged_on is None else day_from_text(charged_on, field="charged-on"),
    )
    outstanding = app.read(balance.outstanding_of, invoice_id=fee.invoice_id)
    if app.json_output:
        emit_json({**fee_dict(fee), "outstanding": outstanding.format()})
        return 0
    emit_line(
        f"charged {fee.amount.format()} {fee.currency} to {fee.invoice_number} for "
        f"{fee.reason} ({_tax_label(fee)}), {outstanding.format()} now open"
    )
    return 0


@invoice_group.command("fees")
@click.argument("number", required=False)
@LIMIT_OPTION
@CSV_OPTION
@click.pass_obj
def fees_command(app: AppContext, number: str | None, limit: int, csv_target: str | None) -> int:
    """List the charges added after issue, newest first, optionally for one invoice."""
    found = app.read(fees.fees, number=number, limit=limit)
    if csv_target is not None:
        return emit_csv(
            headers=FEE_HEADERS,
            rows=[fee_row(fee) for fee in found],
            target=csv_target,
            label="charges",
        )
    if app.json_output:
        emit_json({"fees": [fee_dict(fee) for fee in found]})
        return 0
    if not found:
        emit_line("no charge has been added to an invoice after it was issued")
        return 0
    emit_line(render_table(FEE_HEADERS, [fee_row(fee) for fee in found]))
    return 0


@invoice_group.command("late-fees")
@click.option("--rate", "rate_text", default=None, help="Percent a month, for example 1.50.")
@click.option(
    "--grace",
    "grace_days",
    type=int,
    default=0,
    show_default=True,
    help="Days past due before a fee is charged at all.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure lateness by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--record",
    "record",
    is_flag=True,
    help="Write the fees to the books instead of only quoting them.",
)
@click.option(
    "--policy",
    "policy",
    is_flag=True,
    help="Charge each customer the rate recorded on their own record instead of one rate.",
)
@click.pass_obj
def late_fees_command(
    app: AppContext,
    rate_text: str | None,
    grace_days: int,
    as_of: str | None,
    record: bool,
    policy: bool,
) -> int:
    """Quote the late fee every overdue bill has earned, or write them to the books."""
    day = app.today() if as_of is None else day_from_text(as_of, field="as-of")
    basis_points = None if rate_text is None else Money.parse(rate_text, field="rate").cents
    run = app.write(
        late_fees.charge_all,
        as_of=day,
        rate_basis_points=basis_points,
        grace_days=grace_days,
        record=record,
        use_policy=policy,
    )
    if app.json_output:
        emit_json(
            {
                "as_of": run.as_of.isoformat(),
                "rate_basis_points": run.rate_basis_points,
                "policy": run.policy,
                "grace_days": run.grace_days,
                "charged": run.charged,
                "total": run.total.format(),
                "quotes": [
                    {
                        "invoice": entry.number,
                        "customer": entry.customer,
                        "currency": entry.currency,
                        "open": entry.open.format(),
                        "days_late": entry.days_late,
                        "fee": entry.fee.format(),
                    }
                    for entry in run.quotes
                ],
            }
        )
        return 0
    if not run.quotes:
        emit_line(f"no bill is late enough for a fee as of {run.as_of.isoformat()}")
        return 0
    verb = "charged" if record else "quoted"
    if run.policy:
        how = "at each customer's own rate"
    else:
        how = f"at {(run.rate_basis_points or 0) / 100:.2f}% a month, {run.grace_days} days grace"
    emit_line(f"{verb} {len(run.quotes)} late fees worth {run.total.format()} {how}")
    emit_line(
        render_table(
            LATE_FEE_HEADERS,
            [
                [
                    entry.number,
                    entry.customer,
                    entry.open.format(),
                    str(entry.days_late),
                    entry.fee.format(),
                ]
                for entry in run.quotes
            ],
        )
    )
    return 0


@invoice_group.command("uncharge")
@click.argument("number")
@click.option(
    "--amount", "amount_text", required=True, help="Charge to take back, for example 25.00."
)
@click.option("--reason", required=True, help="Why it is being taken back, kept with it.")
@click.option("--reversed-on", "reversed_on", default=None, help="Day of the reversal, YYYY-MM-DD.")
@click.option(
    "--taxed/--untaxed",
    default=None,
    help="Choose which fees to reverse. Enter the pre-tax amount.",
)
@click.pass_obj
def uncharge_command(
    app: AppContext,
    number: str,
    amount_text: str,
    reason: str,
    reversed_on: str | None,
    taxed: bool | None,
) -> int:
    """Take a charge back off an invoice, leaving both the charge and the reason on it."""
    fee = app.write(
        fees.reverse,
        taxable=taxed,
        number=number,
        amount=Money.parse(amount_text, field="amount"),
        reason=reason,
        reversed_on=None
        if reversed_on is None
        else day_from_text(reversed_on, field="reversed-on"),
    )
    outstanding = app.read(balance.outstanding_of, invoice_id=fee.invoice_id)
    if app.json_output:
        emit_json({**fee_dict(fee), "outstanding": outstanding.format()})
        return 0
    emit_line(
        f"took {Money(abs(fee.amount.cents)).format()} {fee.currency} back off "
        f"{fee.invoice_number} for "
        f"{fee.reason} ({_tax_label(fee)}), {outstanding.format()} now open"
    )
    return 0


@invoice_group.command("write-off-candidates")
@click.option("--older-than", "older_than", type=int, required=True, help="Days past due.")
@click.option("--reason", required=True, help="Why the money is being given up.")
@click.option("--as-of", "as_of", default=None, help="Day to judge lateness by, YYYY-MM-DD.")
@click.option("--record", "record", is_flag=True, help="Write the write-offs, not just show them.")
@click.pass_obj
def write_off_candidates_command(
    app: AppContext, older_than: int, reason: str, as_of: str | None, record: bool
) -> int:
    """Give up on every late bill nothing has been paid against, in one pass."""
    day = app.today() if as_of is None else day_from_text(as_of, field="as-of")
    database = app.require_database()
    candidates = overdue.write_off_candidates(
        database.read(), as_of=day, older_than_days=older_than
    )
    written = 0
    if record and candidates:
        written = len(
            app.write(
                writeoff.write_off_candidates,
                as_of=day,
                older_than_days=older_than,
                reason=reason,
            )
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "older_than_days": older_than,
                "candidates": [entry.number for entry in candidates],
                "written": written,
            }
        )
        return 0
    if not candidates:
        emit_line("no late bill is that old with nothing paid against it")
        return 0
    for entry in candidates:
        emit_line(f"  {entry.number} {entry.customer}: {entry.open.format()} open")
    if record:
        emit_line(f"wrote off {written} bills for {reason}")
    else:
        emit_line(f"{len(candidates)} bills would be written off; run again with --record")
    return 0


@invoice_group.command("credit-batch")
@click.option("--customer", required=True, help="Partner code the credit belongs to.")
@click.option("--amount", "amount_text", required=True, help="Credit to apply, for example 120.00.")
@click.option("--reason", required=True, help="Why the money is being taken off, kept with it.")
@click.option("--credited-on", "credited_on", default=None, help="Day of the credit, YYYY-MM-DD.")
@SEPARATE_ENTRY
@click.pass_obj
def credit_batch_command(
    app: AppContext,
    customer: str,
    amount_text: str,
    reason: str,
    credited_on: str | None,
    separate: bool,
) -> int:
    """Take one credit off a customer's open bills, oldest first."""
    written = app.write(
        credit_notes.apply_credit,
        separate=separate,
        customer=customer,
        amount=Money.parse(amount_text, field="amount"),
        reason=reason,
        on=None if credited_on is None else day_from_text(credited_on, field="credited-on"),
    )
    if app.json_output:
        emit_json(
            {
                "customer": customer,
                "reason": reason,
                "applied": [
                    {
                        "invoice": credit.invoice_number,
                        "amount": credit.amount.format(),
                        "currency": credit.currency,
                    }
                    for credit in written
                ],
                "count": len(written),
            }
        )
        return 0
    rows = [[credit.invoice_number, credit.amount.format(), credit.currency] for credit in written]
    emit_line(render_table(("INVOICE", "CREDITED", "CURRENCY"), rows))
    emit_line(
        f"{Money(sum(credit.amount.cents for credit in written)).format()} credited "
        f"across {len(written)} invoices for {customer}"
    )
    return 0
