"""
How much of each supplier's stock is standing under a hold.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import hold_share

HEADERS = ("SUPPLIER", "LOTS", "HELD", "SHARE")


@report_group.command("hold-share")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=hold_share.MAX_ROWS,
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
def hold_share_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which suppliers have stock under a hold, the worst share first."""
    found = app.read(hold_share.report, limit=limit)
    rows = [[row.supplier, str(row.lots), str(row.held), f"{row.share}%"] for row in found.rows]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "lots": found.lots,
                "held": found.held,
                "suppliers": [
                    {
                        "supplier": row.supplier,
                        "lots": row.lots,
                        "held": row.held,
                        "share": row.share,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no supplier has stock under a hold")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{found.held} of {found.lots} lots held by {len(found.rows)} suppliers")
    return 0
