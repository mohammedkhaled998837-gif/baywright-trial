"""The busy-dock page: days with more deliveries than the dock can take.

Its own module because the receipt reports in :mod:`baywright.cli.commands.report_receipts`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import expected_load

EMPTY_HEADERS = ("EXPECTED ON", "RECEIPTS", "SUPPLIERS")


@report_group.command("expected-load")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def expected_load_command(app: AppContext, csv_target: str | None) -> int:
    """Days with three or more deliveries due, which is where receiving becomes a backlog."""
    found = app.read(expected_load.busy_days)
    rows = [[row.expected_on, str(row.receipts), row.suppliers] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="days")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "days": [
                    {
                        "expected_on": row.expected_on,
                        "receipts": row.receipts,
                        "suppliers": row.suppliers,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no day has three deliveries due")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} days have three or more deliveries due")
    return 0
