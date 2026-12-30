"""The dribs page: suppliers delivering in pieces.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import supplier_drip

EMPTY_HEADERS = ("SUPPLIER", "DELIVERIES")


@report_group.command("supplier-drip")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def supplier_drip_command(app: AppContext, csv_target: str | None) -> int:
    """Suppliers with three or more deliveries this week, which is receiving nobody ordered."""
    found = app.read(supplier_drip.dripping_suppliers)
    rows = [[row.code, str(row.deliveries)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "suppliers": [{"code": row.code, "deliveries": row.deliveries} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("no supplier is delivering in pieces this week")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} suppliers are delivering in pieces this week")
    return 0
