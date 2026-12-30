"""One lot's movements, under the lot group.

Its own module because :mod:`baywright.cli.commands.lots` already fills a page; the group object is
imported from there so the command sits under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import lot_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lot_trace

TRACE_HEADERS = ("AT", "KIND", "QUANTITY", "REFERENCE")


@lot_group.command("trace")
@click.argument("reference")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lot_trace_command(app: AppContext, reference: str, csv_target: str | None) -> int:
    """Every move of one lot, newest first, with the document behind it."""
    found = app.read(lot_trace.trace, reference=reference)
    rows = [[move.at, move.kind, move.quantity.format(), move.reference] for move in found]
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
                        "quantity": move.quantity.format(),
                        "reference": move.reference,
                    }
                    for move in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("this lot has not moved")
        return 0
    emit_line(render_table(TRACE_HEADERS, rows))
    emit_line(f"{len(found)} moves")
    return 0
