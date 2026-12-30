"""The billing-cadence page: how often each customer is actually billed.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import billing_cadence

CADENCE_HEADERS = ("CUSTOMER", "BILLS", "SHORTEST", "AVERAGE", "LONGEST")


@report_group.command("billing-cadence")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def billing_cadence_command(app: AppContext, csv_target: str | None) -> int:
    """The days between each customer's bills, the longest cycle first."""
    found = app.read(billing_cadence.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.bills),
            str(entry.shortest),
            str(entry.average),
            str(entry.longest),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CADENCE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "bills": entry.bills,
                        "shortest_days": entry.shortest,
                        "average_days": entry.average,
                        "longest_days": entry.longest,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer has been billed twice yet")
        return 0
    emit_line(render_table(CADENCE_HEADERS, rows))
    slowest = found[0]
    emit_line(
        f"{len(found)} customers, the longest cycle is {slowest.customer} at {slowest.longest} days"
    )
    return 0
