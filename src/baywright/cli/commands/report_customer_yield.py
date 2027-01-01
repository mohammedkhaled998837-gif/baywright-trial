"""The customer-yield page: what each customer is worth per bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customer_yield


@report_group.command("customer-yield")
@CSV_OPTION
@click.pass_obj
def customer_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's bills are worth, the largest bill first."""
    found = app.read(customer_yield.by_customer)

    def closing() -> str:
        best = found[0]
        return (
            f"{len(found)} customers, "
            f"the largest bill is {best.customer} at {best.per_bill.format()}"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "CHARGED", "PER BILL"),
        rows=[
            [entry.customer, str(entry.bills), entry.charged.format(), entry.per_bill.format()]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "billed": app.read(customer_yield.book).format(),
            "customers": [
                {
                    "customer": entry.customer,
                    "bills": entry.bills,
                    "charged": entry.charged.format(),
                    "per_bill": entry.per_bill.format(),
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
