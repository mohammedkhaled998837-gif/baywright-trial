"""The item-movement page: how many times each item was touched.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_move_count

MOVE_HEADERS = ("SKU", "MOVES", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("item-moves")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_moves_command(app: AppContext, csv_target: str | None) -> int:
    """How many times each item was touched, and what part of the handling it is."""
    found = app.read(item_move_count.by_item)
    rows = [[row.sku, str(row.moves), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=MOVE_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "moves": row.moves, "share_basis_points": share}
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no stock has moved yet")
        return 0
    emit_line(render_table(MOVE_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} items, {top.sku} is {_percent(top_share)}% of the handling")
    return 0
