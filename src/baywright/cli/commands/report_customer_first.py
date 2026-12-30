"""The first-bill page: when each customer was first billed and what they are worth since.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_first

FIRST_HEADERS = ("CUSTOMER", "FIRST BILLED", "LAST BILLED", "BILLS", "BILLED")


@report_group.command("customer-first")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_first_command(app: AppContext, csv_target: str | None) -> int:
    """When each customer was first billed, and what they have been billed since."""
    found = app.read(customer_first.by_customer)
    rows = [
        [
            entry.customer,
            entry.first_billed.isoformat(),
            entry.last_billed.isoformat(),
            str(entry.bills),
            entry.billed.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=FIRST_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(FIRST_HEADERS, rows))
    newest = found[0]
    emit_line(f"{len(found)} customers, the newest is {newest.customer} from {newest.first_billed}")
    return 0
