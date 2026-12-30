"""The transfer log: stock that moved inside the building.

Its own module because the stock reports already fill a page; the group object is imported from
there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import transfer_log

EMPTY_HEADERS = ("AT", "SKU", "UNITS", "FROM", "TO", "NOTE")


@report_group.command("transfer-log")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def transfer_log_command(app: AppContext, csv_target: str | None) -> int:
    """Every transfer between two locations, newest first."""
    found = app.read(transfer_log.entries)
    rows = [
        [row.at, row.sku, row.quantity.format(), row.source, row.target, row.note] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="transfers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "transfers": [
                    {
                        "at": row.at,
                        "sku": row.sku,
                        "quantity": row.quantity.format(),
                        "from": row.source,
                        "to": row.target,
                        "note": row.note,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing has been transferred")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} transfers")
    return 0
