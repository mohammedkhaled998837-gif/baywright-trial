"""The early-payment page: who pays before the day they were asked for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import early_payment

PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "DUE", "PAID", "DAYS EARLY", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS EARLY", "AMOUNT")


@report_group.command("early-payment")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per payment.",
)
@CSV_OPTION
@click.pass_obj
def early_payment_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """Which payments arrived before the day they were due."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(early_payment.payments)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.due_on.isoformat(),
            entry.paid_on.isoformat(),
            str(entry.days_early),
            entry.amount.format(),
        ]
        for entry in found
    ]

    def closing() -> str:
        earliest = found[0]
        return (
            f"{len(found)} early payments, the earliest {earliest.invoice} at "
            f"{earliest.days_early} days"
        )

    return emit_report(
        app,
        headers=PAYMENT_HEADERS,
        rows=rows,
        target=csv_target,
        label="payments",
        document=lambda: (
            {
                "count": len(found),
                "payments": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "due": entry.due_on.isoformat(),
                        "paid": entry.paid_on.isoformat(),
                        "days_early": entry.days_early,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        ),
        empty="no payment has arrived before its due day",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same payments per customer, the earliest average first."""
    found = app.read(early_payment.by_customer)
    rows = [
        [entry.customer, str(entry.payments), str(entry.days), entry.amount.format()]
        for entry in found
    ]

    def closing() -> str:
        earliest = found[0]
        return (
            f"{len(found)} customers pay early, the earliest {earliest.customer} by {earliest.days}"
        )

    return emit_report(
        app,
        headers=CUSTOMER_HEADERS,
        rows=rows,
        target=csv_target,
        label="customers",
        document=lambda: (
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "payments": entry.payments,
                        "average_days_early": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        ),
        empty="no payment has arrived before its due day",
        closing=closing,
    )
