"""
Whose stock is standing in each place.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import place_supplier_share

HEADERS = ("PLACE", "SUPPLIER", "LOTS", "TOTAL", "SHARE")


@report_group.command("place-supplier-share")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=place_supplier_share.MAX_ROWS,
    show_default=True,
    help="How many stock rows, lots and places to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def place_supplier_share_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Whose stock stands in each place, the fullest place first."""
    found = app.read(place_supplier_share.report, limit=limit)
    rows = [
        [row.place, row.supplier, str(row.lots), str(row.total), f"{row.share}%"]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="places")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("no place holds a lot from a supplier")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.rows)} places, {found.mixed} holding more than one supplier")
    return 0
