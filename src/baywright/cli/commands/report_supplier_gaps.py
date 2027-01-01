"""
The supplier gap page: suppliers we take deliveries from and cannot ring.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_SCAN_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import supplier_gaps


@report_group.command("supplier-gaps")
@RECEIPT_SCAN_LIMIT
@CSV_OPTION
@click.pass_obj
def supplier_gaps_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Suppliers with posted deliveries and no number to ring them on."""
    found = app.read(supplier_gaps.gaps, limit=limit)
    return emit_report(
        app,
        headers=("CODE", "NAME", "DELIVERIES", "LAST"),
        rows=[
            [gap.code, gap.name, str(gap.deliveries), gap.last_on.isoformat()] for gap in found.gaps
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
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
        },
        empty="every supplier we have taken a delivery from can be rung",
        closing=lambda: (
            f"{len(found.gaps)} suppliers cannot be rung, "
            f"{found.deliveries} deliveries between them"
        ),
    )
