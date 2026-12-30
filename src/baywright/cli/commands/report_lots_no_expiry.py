"""The undated-lots page: lots of a dated item with no expiry date.

Its own module because the lot reports in :mod:`baywright.cli.commands.report_lots` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lots_no_expiry

EMPTY_HEADERS = ("LOT", "SKU", "RECEIVED AT")


@report_group.command("lots-no-expiry")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lots_no_expiry_command(app: AppContext, csv_target: str | None) -> int:
    """Lots of a dated item with no expiry date, which is stock nothing can age."""
    found = app.read(lots_no_expiry.lots_without_expiry)
    rows = [[row.code, row.sku, row.received_at] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "lots": [
                    {"code": row.code, "sku": row.sku, "received_at": row.received_at}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every live lot of a dated item carries an expiry date")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} lots of dated items carry no expiry date")
    return 0
