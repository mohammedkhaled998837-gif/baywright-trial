"""
Whether an order can be picked, under the order group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_pickable

HEADERS = ("LINE", "SKU", "NEEDED", "PICKABLE", "SHORT")


@order_group.command("pickable")
@click.argument("number")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the lines as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_pickable_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """Check an order's lines against the stock a picker can reach."""
    found = app.read(order_pickable.check, number=number)
    if csv_target is not None:
        return emit_csv(
            headers=HEADERS,
            rows=[
                [
                    str(line.line_no),
                    line.sku,
                    line.needed.format(),
                    line.pickable.format(),
                    line.short.format(),
                ]
                for line in found.lines
            ],
            target=csv_target,
            label="lines",
        )
    if app.json_output:
        emit_json(
            {
                "number": found.number,
                "status": found.status,
                "ready": found.ready,
                "short": found.short,
                "lines": [
                    {
                        "line_no": line.line_no,
                        "sku": line.sku,
                        "needed": line.needed.format(),
                        "pickable": line.pickable.format(),
                        "short": line.short.format(),
                    }
                    for line in found.lines
                ],
            }
        )
        return 0
    if not found.lines:
        emit_line(f"{found.number} has no lines to pick")
        return 0
    emit_line(
        render_table(
            HEADERS,
            [
                [
                    str(line.line_no),
                    line.sku,
                    line.needed.format(),
                    line.pickable.format(),
                    line.short.format(),
                ]
                for line in found.lines
            ],
        )
    )
    if found.ready:
        emit_line(f"{found.number} can be picked in full")
        return 0
    emit_line(f"{found.number} is short on {found.short} of {len(found.lines)} lines")
    return 0
