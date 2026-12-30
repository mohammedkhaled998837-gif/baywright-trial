"""The one-line-receipts page: deliveries that carried one product.

Its own module because the receipt reports in :mod:`baywright.cli.commands.report_receipts`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipts_one_line

EMPTY_HEADERS = ("RECEIPT", "SUPPLIER", "UNITS", "POSTED ON")


@report_group.command("receipts-one-line")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipts_one_line_command(app: AppContext, csv_target: str | None) -> int:
    """Posted receipts with one line, which cost a full delivery to take in."""
    found = app.read(receipts_one_line.receipts_with_one_line)
    rows = [[row.number, row.supplier, row.units.format(), row.posted_on] for row in found]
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
                        "units": row.units.format(),
                        "posted_on": row.posted_on,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no posted receipt carries a single line")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} posted receipts carry a single line")
    return 0
