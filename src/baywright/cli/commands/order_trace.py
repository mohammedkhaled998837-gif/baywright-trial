"""The movements behind one order, under the order group.

Its own module because the document commands already fills a page; the group object is
imported from there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_trace

TRACE_HEADERS = ("AT", "KIND", "SKU", "QUANTITY")


@order_group.command("trace")
@click.argument("number")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_trace_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """Every stock movement one order caused, oldest first."""
    found = app.read(order_trace.trace, number=number)
    rows = [[move.at, move.kind, move.sku, move.quantity.format()] for move in found]
    if csv_target is not None:
        return emit_csv(headers=TRACE_HEADERS, rows=rows, target=csv_target, label="moves")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "moves": [
                    {
                        "at": move.at,
                        "kind": move.kind,
                        "sku": move.sku,
                        "quantity": move.quantity.format(),
                    }
                    for move in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("this order has not moved any stock")
        return 0
    emit_line(render_table(TRACE_HEADERS, rows))
    emit_line(f"{len(found)} moves")
    return 0
