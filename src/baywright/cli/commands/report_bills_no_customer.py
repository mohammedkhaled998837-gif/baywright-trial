"""The orphan-bills page: live bills that belong to no customer."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bills_no_customer


@report_group.command("bills-no-customer")
@CSV_OPTION
@click.pass_obj
def bills_no_customer_command(app: AppContext, csv_target: str | None) -> int:
    """Live bills that belong to no customer, so nobody can be asked to pay them."""
    found = app.read(bills_no_customer.bills)
    return emit_report(
        app,
        headers=("BILL", "PERIOD", "TOTAL"),
        rows=[[bill.number, bill.period, bill.total.format()] for bill in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "number": bill.number,
                    "period": bill.period,
                    "total": bill.total.format(),
                }
                for bill in found
            ],
        },
        empty="every live bill belongs to a customer",
        closing=lambda: (
            f"{len(found)} bills with no customer, "
            f"{app.read(bills_no_customer.money).format()} nobody can be asked for"
        ),
    )
