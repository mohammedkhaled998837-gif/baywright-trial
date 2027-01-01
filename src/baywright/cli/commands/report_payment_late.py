"""The lateness page: how late the money arrives against the day it was due."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import payment_late

PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "DUE", "PAID", "DAYS LATE", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS LATE", "WORST DAYS LATE")


@report_group.command("payment-late")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per payment.",
)
@CSV_OPTION
@click.pass_obj
def payment_late_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days after its due day each payment arrived."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(payment_late.payments)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.due_on.isoformat(),
            entry.paid_on.isoformat(),
            str(entry.days_late),
            entry.amount.format(),
        ]
        for entry in found
    ]

    def closing() -> str:
        latest = found[0]
        return f"{len(found)} payments, the latest was {latest.invoice} at {latest.days_late} days"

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
                        "days_late": entry.days_late,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        ),
        empty="no payment has been received against a dated bill",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same payments per customer, the latest average first."""
    found = app.read(payment_late.by_customer)
    rows = [
        [entry.customer, str(entry.payments), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]

    def closing() -> str:
        latest = found[0]
        return f"{len(found)} customers, the latest average is {latest.customer} at {latest.days}"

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
                        "average_days_late": entry.days,
                        "worst_days_late": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no payment has been received against a dated bill",
        closing=closing,
    )
