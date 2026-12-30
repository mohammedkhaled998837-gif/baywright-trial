"""The expired-but-available page: lots past their date nobody stopped.

Its own module because the lot reports in :mod:`baywright.cli.commands.report_lots` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lots_available_expired

EMPTY_HEADERS = ("LOT", "SKU", "EXPIRED ON", "UNITS")


@report_group.command("lots-available-expired")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lots_available_expired_command(app: AppContext, csv_target: str | None) -> int:
    """Available lots already past their date, which the allocator will still pick."""
    found = app.read(lots_available_expired.expired_available)
    rows = [[row.code, row.sku, row.expired_on, row.quantity.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "lots": [
                    {
                        "code": row.code,
                        "sku": row.sku,
                        "expired_on": row.expired_on,
                        "quantity": row.quantity.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no available lot is past its date")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} available lots are past their date")
    return 0
