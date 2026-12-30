"""
The supplier gap page: suppliers we take deliveries from and cannot ring.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import supplier_gaps

HEADERS = ("CODE", "NAME", "DELIVERIES", "LAST")


@report_group.command("supplier-gaps")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=supplier_gaps.MAX_ROWS,
    show_default=True,
    help="How many receipts to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def supplier_gaps_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Suppliers with posted deliveries and no number to ring them on."""
    found = app.read(supplier_gaps.gaps, limit=limit)
    rows = [
        [gap.code, gap.name, str(gap.deliveries), gap.last_on.isoformat()] for gap in found.gaps
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "checked": found.checked,
                "deliveries": found.deliveries,
                "suppliers": [
                    {
                        "code": gap.code,
                        "name": gap.name,
                        "deliveries": gap.deliveries,
                        "last_on": gap.last_on.isoformat(),
                    }
                    for gap in found.gaps
                ],
            }
        )
        return 0
    if not found.gaps:
        emit_line("every supplier we have taken a delivery from can be rung")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.gaps)} suppliers cannot be rung, {found.deliveries} deliveries between them"
    )
    return 0
