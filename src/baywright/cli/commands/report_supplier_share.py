"""
How much of the building came from each supplier.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import supplier_share

HEADERS = ("SUPPLIER", "LOTS", "SHARE")


@report_group.command("supplier-share")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=supplier_share.MAX_ROWS,
    show_default=True,
    help="How many lots and partners to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def supplier_share_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which suppliers the stock came from, the largest share first."""
    found = app.read(supplier_share.report, limit=limit)
    rows = [[row.supplier, str(row.lots), f"{row.share}%"] for row in found.rows]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "lots": found.lots,
                "top": found.top,
                "suppliers": [
                    {"supplier": row.supplier, "lots": row.lots, "share": row.share}
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no lot came from a supplier")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.rows)} suppliers sent {found.lots} lots, the largest {found.top}%")
    return 0
