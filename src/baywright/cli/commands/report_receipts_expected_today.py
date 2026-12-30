"""Today's dock plan: the deliveries expected today.

Its own module because the receipt reports in :mod:`baywright.cli.commands.report_receipts`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipts_expected_today

EMPTY_HEADERS = ("SUPPLIER", "RECEIPT")


@report_group.command("receipts-expected-today")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipts_expected_today_command(app: AppContext, csv_target: str | None) -> int:
    """Deliveries expected today, which is the dock plan a receiver can act on."""
    found = app.read(receipts_expected_today.due_today)
    rows = [[row.supplier, row.number] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "receipts": [{"number": row.number, "supplier": row.supplier} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("nothing is expected today")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} deliveries are expected today")
    return 0
