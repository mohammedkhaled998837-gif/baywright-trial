"""The open-bills page: how many bills each customer still has open."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import open_bills


@report_group.command("open-bills")
@CSV_OPTION
@click.pass_obj
def open_bills_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer still has open, and what an average one owes."""
    found = app.read(open_bills.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "OPEN BILLS", "OWED", "AVERAGE"),
        rows=[
            [entry.customer, str(entry.bills), entry.open.format(), entry.average.format()]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "open_bills": entry.bills,
                    "owed": entry.open.format(),
                    "average": entry.average.format(),
                }
                for entry in found
            ],
        },
        empty="no bill is open",
        closing=lambda: (
            f"{len(found)} customers, the most bills is {found[0].customer} at {found[0].bills}"
        ),
    )
