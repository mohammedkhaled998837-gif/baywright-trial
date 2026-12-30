"""The billing-volume page: how many bills each month issued and what they carried.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import invoice_volume

VOLUME_HEADERS = ("MONTH", "BILLS", "CHARGED", "AVERAGE")


@report_group.command("billing-volume")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def invoice_volume_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month issued and what an average one carried."""
    found = app.read(invoice_volume.by_month)
    rows = [
        [entry.month, str(entry.bills), entry.charged.format(), entry.average.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=VOLUME_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "charged": entry.charged.format(),
                        "average": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(VOLUME_HEADERS, rows))
    bills = sum(entry.bills for entry in found)
    emit_line(f"{len(found)} months, {bills} bills issued")
    return 0
