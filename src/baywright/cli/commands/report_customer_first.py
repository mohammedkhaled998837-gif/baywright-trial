"""The first-bill page: when each customer was first billed and what they are worth since."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customer_first


@report_group.command("customer-first")
@CSV_OPTION
@click.pass_obj
def customer_first_command(app: AppContext, csv_target: str | None) -> int:
    """When each customer was first billed, and what they have been billed since."""
    found = app.read(customer_first.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "FIRST BILLED", "LAST BILLED", "BILLS", "BILLED"),
        rows=[
            [
                entry.customer,
                entry.first_billed.isoformat(),
                entry.last_billed.isoformat(),
                str(entry.bills),
                entry.billed.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "billed": app.read(customer_first.book).format(),
            "customers": [
                {
                    "customer": entry.customer,
                    "first_billed": entry.first_billed.isoformat(),
                    "last_billed": entry.last_billed.isoformat(),
                    "bills": entry.bills,
                    "billed": entry.billed.format(),
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, "
            f"the newest is {found[0].customer} from {found[0].first_billed}"
        ),
    )
