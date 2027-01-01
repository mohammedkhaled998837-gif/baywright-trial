"""The movements behind one order, under the order group.

Its own module because the document commands already fills a page; the group object is
imported from there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import order_trace

TRACE_HEADERS = ("AT", "KIND", "SKU", "QUANTITY")


@order_group.command("trace")
@click.argument("number")
@CSV_OPTION
@click.pass_obj
def order_trace_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """Every stock movement one order caused, oldest first."""
    found = app.read(order_trace.trace, number=number)
    rows = [[move.at, move.kind, move.sku, move.quantity.format()] for move in found]
    return emit_report(
        app,
        headers=TRACE_HEADERS,
        rows=rows,
        target=csv_target,
        label="moves",
        document=lambda: (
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
        ),
        empty="this order has not moved any stock",
        closing=lambda: f"{len(found)} moves",
    )
