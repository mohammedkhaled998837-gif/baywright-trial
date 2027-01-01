"""The item-movement page: how many times each item was touched."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import item_move_count


@report_group.command("item-moves")
@CSV_OPTION
@click.pass_obj
def item_moves_command(app: AppContext, csv_target: str | None) -> int:
    """How many times each item was touched, and what part of the handling it is."""
    found = app.read(item_move_count.by_item)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} items, {top.sku} is {percent(top_share)}% of the handling"

    return emit_report(
        app,
        headers=("SKU", "MOVES", "SHARE %"),
        rows=[[row.sku, str(row.moves), percent(share)] for row, share in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {"sku": row.sku, "moves": row.moves, "share_basis_points": share}
                for row, share in found
            ],
        },
        empty="no stock has moved yet",
        closing=closing,
    )
