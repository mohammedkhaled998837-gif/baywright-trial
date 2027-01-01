"""One lot's movements, under the lot group.

Its own module because :mod:`baywright.cli.commands.lots` already fills a page; the group object is
imported from there so the command sits under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import lot_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lot_trace

TRACE_HEADERS = ("AT", "KIND", "QUANTITY", "REFERENCE")


@lot_group.command("trace")
@click.argument("reference")
@CSV_OPTION
@click.pass_obj
def lot_trace_command(app: AppContext, reference: str, csv_target: str | None) -> int:
    """Every move of one lot, newest first, with the document behind it."""
    found = app.read(lot_trace.trace, reference=reference)
    rows = [[move.at, move.kind, move.quantity.format(), move.reference] for move in found]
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
                        "quantity": move.quantity.format(),
                        "reference": move.reference,
                    }
                    for move in found
                ],
            }
        ),
        empty="this lot has not moved",
        closing=lambda: f"{len(found)} moves",
    )
