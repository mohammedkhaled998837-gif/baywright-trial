"""The supplier-lines page: how many lines each supplier's receipts carried.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import supplier_lines

LINES_HEADERS = ("SUPPLIER", "RECEIPTS", "LINES", "AVERAGE LINES")


@report_group.command("supplier-lines")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def supplier_lines_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines each supplier's receipts carried, and the average arrival."""
    found = app.read(supplier_lines.by_supplier)
    rows = [
        [row.supplier, str(row.receipts), str(row.lines), str(row.average_lines)] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LINES_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "suppliers": [
                    {
                        "supplier": row.supplier,
                        "receipts": row.receipts,
                        "lines": row.lines,
                        "average_lines": row.average_lines,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no receipt has been created yet")
        return 0
    emit_line(render_table(LINES_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} suppliers, {top.supplier} averages {top.average_lines} lines")
    return 0
