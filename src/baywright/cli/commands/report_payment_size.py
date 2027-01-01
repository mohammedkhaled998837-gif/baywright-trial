"""The payment-size page: how a customer pays, in how many pieces."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import payment_size


@report_group.command("payment-size")
@CSV_OPTION
@click.pass_obj
def payment_size_command(app: AppContext, csv_target: str | None) -> int:
    """How many payments each customer's bills took, and what each payment was worth."""
    found = app.read(payment_size.by_customer)

    def closing() -> str:
        most = found[0]
        return (
            f"{len(found)} customers, the most pieces is {most.customer} at {most.per_bill} a bill"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "PAYMENTS", "BILLS", "PAID", "AVERAGE", "PER BILL"),
        rows=[
            [
                entry.customer,
                str(entry.payments),
                str(entry.bills),
                entry.paid.format(),
                entry.average.format(),
                str(entry.per_bill),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "payments": entry.payments,
                    "bills": entry.bills,
                    "paid": entry.paid.format(),
                    "average": entry.average.format(),
                    "per_bill": entry.per_bill,
                }
                for entry in found
            ],
        },
        empty="no payment has been received yet",
        closing=closing,
    )
