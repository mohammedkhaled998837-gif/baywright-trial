"""The bill-count page: how many bills each customer has had.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_bill_count

COUNT_HEADERS = ("CUSTOMER", "BILLS", "CHARGED", "AVERAGE")


@report_group.command("customer-bill-count")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_bill_count_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer has had, and what an average one came to."""
    found = app.read(customer_bill_count.by_customer)
    rows = [
        [row.customer, str(row.bills), row.charged.format(), row.average.format()] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=COUNT_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "bills": row.bills,
                        "charged": row.charged.format(),
                        "average": row.average.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(COUNT_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} customers, {top.customer} has had {top.bills} bills")
    return 0
