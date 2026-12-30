"""
The supplier gap page: which suppliers' deliveries keep disagreeing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_gaps_by_supplier

HEADERS = ("SUPPLIER", "NAME", "LINES", "GAP")


@report_group.command("receipt-gaps-by-supplier")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_gaps_by_supplier.MAX_ROWS,
    show_default=True,
    help="How many receipts to check.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_gaps_by_supplier_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which suppliers' deliveries disagree with their paperwork, the largest gap first."""
    found = app.read(receipt_gaps_by_supplier.report, limit=limit)
    rows = [
        [supplier.code, supplier.name, str(supplier.lines), supplier.gap.format()]
        for supplier in found.suppliers
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "checked": found.checked,
                "gap": found.gap.format(),
                "suppliers": [
                    {
                        "code": supplier.code,
                        "name": supplier.name,
                        "lines": supplier.lines,
                        "gap": supplier.gap.format(),
                        "short": supplier.short,
                    }
                    for supplier in found.suppliers
                ],
            }
        )
        return 0
    if not found.suppliers:
        emit_line(f"no supplier disagrees with the ledger on {found.checked} posted receipts")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.suppliers)} suppliers off, {found.gap.format()} in total")
    return 0
