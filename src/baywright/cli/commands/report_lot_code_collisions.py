"""The colliding-codes page: one lot code on two items."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lot_code_collisions


@report_group.command("lot-code-collisions")
@CSV_OPTION
@click.pass_obj
def lot_code_collisions_command(app: AppContext, csv_target: str | None) -> int:
    """Lot codes two items answer to, which a recall has to pull both of."""
    found = app.read(lot_code_collisions.colliding_codes)
    return emit_report(
        app,
        headers=("LOT CODE", "SKUS"),
        rows=[[row.code, ", ".join(row.skus)] for row in found],
        target=csv_target,
        label="codes",
        document=lambda: {
            "count": len(found),
            "codes": [{"code": row.code, "skus": list(row.skus)} for row in found],
        },
        empty="every lot code belongs to one item",
        closing=lambda: f"{len(found)} lot codes are shared by more than one item",
    )
