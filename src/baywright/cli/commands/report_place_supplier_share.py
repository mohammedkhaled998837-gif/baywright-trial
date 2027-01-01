"""
Whose stock is standing in each place.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, STOCK_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import place_supplier_share


@report_group.command("place-supplier-share")
@STOCK_LIMIT
@CSV_OPTION
@click.pass_obj
def place_supplier_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Whose stock stands in each place, the fullest place first."""
    found = app.read(place_supplier_share.report, limit=limit)
    return emit_report(
        app,
        headers=("PLACE", "SUPPLIER", "LOTS", "TOTAL", "SHARE"),
        rows=[
            [row.place, row.supplier, str(row.lots), str(row.total), f"{row.share}%"]
            for row in found.rows
        ],
        target=csv_target,
        label="places",
        document=lambda: {
            "mixed": found.mixed,
            "places": [
                {
                    "place": row.place,
                    "supplier": row.supplier,
                    "lots": row.lots,
                    "total": row.total,
                    "share": row.share,
                }
                for row in found.rows
            ],
        },
        empty="no place holds a lot from a supplier",
        closing=lambda: f"{len(found.rows)} places, {found.mixed} holding more than one supplier",
    )
