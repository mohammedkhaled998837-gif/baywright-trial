"""The payment-pace page: how long each customer takes to pay a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import format_cents
from baywright.cli.render.report_tables import bill_delays, customer_delays
from baywright.store import payment_pace

CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS", "WORST DAYS", "PAID")
PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "PAID", "DAYS", "AMOUNT")


@report_group.command("payment-pace")
@click.option(
    "--by-payment",
    "by_payment",
    is_flag=True,
    help="One line per payment instead of one line per customer.",
)
@CSV_OPTION
@click.pass_obj
def payment_pace_command(app: AppContext, by_payment: bool, csv_target: str | None) -> int:
    """How many days each customer took between the bill going out and the money arriving."""
    if by_payment:
        return _by_payment(app, csv_target)
    found = app.read(payment_pace.by_customer)

    def closing() -> str:
        slowest = found[0]
        return f"{len(found)} customers, the slowest is {slowest.customer} at {slowest.days} days"

    return customer_delays(
        app,
        [(r.customer, r.payments, r.days, r.worst_days, r.amount) for r in found],
        csv_target,
        headers=CUSTOMER_HEADERS,
        fields=("payments", "paid"),
        empty="no payment has been received yet",
        closing=closing,
    )


def _by_payment(app: AppContext, csv_target: str | None) -> int:
    """The same money, one line per payment, the slowest first."""
    found = app.read(payment_pace.payments)

    def closing() -> str:
        total = sum(entry.amount.cents for entry in found)
        return f"{len(found)} payments, {format_cents(total)} received"

    return bill_delays(
        app,
        [(r.invoice, r.customer, r.issued_on, r.paid_on, r.days, r.amount) for r in found],
        csv_target,
        headers=PAYMENT_HEADERS,
        label="payments",
        fields=("payments", "paid"),
        empty="no payment has been received yet",
        closing=closing,
    )
