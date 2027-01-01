"""
The supplier gap page: which suppliers' deliveries keep disagreeing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_CHECK_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import receipt_gaps_by_supplier


@report_group.command("receipt-gaps-by-supplier")
@RECEIPT_CHECK_LIMIT
@CSV_OPTION
@click.pass_obj
def receipt_gaps_by_supplier_command(
    app: AppContext, limit: int | None, csv_target: str | None
) -> int:
    """Which suppliers' deliveries disagree with their paperwork, the largest gap first."""
    found = app.read(receipt_gaps_by_supplier.report, limit=limit)
    return emit_report(
        app,
        headers=("SUPPLIER", "NAME", "LINES", "GAP"),
        rows=[
            [supplier.code, supplier.name, str(supplier.lines), supplier.gap.format()]
            for supplier in found.suppliers
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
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
        },
        empty=f"no supplier disagrees with the ledger on {found.checked} posted receipts",
        closing=lambda: f"{len(found.suppliers)} suppliers off, {found.gap.format()} in total",
    )
