"""The empty-receipts page: receipts booked in with nothing on them.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipts_no_lines

EMPTY_HEADERS = ("RECEIPT", "SUPPLIER", "POSTED AT")


@report_group.command("receipts-no-lines")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipts_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Posted receipts that carry nothing, which is a truck nobody recorded."""
    found = app.read(receipts_no_lines.receipts)
    rows = [[row.number, row.supplier, row.posted_at] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "receipts": [
                    {
                        "number": row.number,
                        "supplier": row.supplier,
                        "posted_at": row.posted_at,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every posted receipt carries something")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} posted receipts carry nothing")
    return 0
