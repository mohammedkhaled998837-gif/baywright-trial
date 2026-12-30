"""The transfer pairs: which places stock moves between.

Its own module because the stock reports already fill a page; the group object is imported from
there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import transfer_pairs

EMPTY_HEADERS = ("FROM", "TO", "MOVES", "UNITS")


@report_group.command("transfer-pairs")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def transfer_pairs_command(app: AppContext, csv_target: str | None) -> int:
    """Pairs of places stock keeps moving between, the busiest first."""
    found = app.read(transfer_pairs.pairs)
    rows = [[row.source, row.target, str(row.moves), row.quantity.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="pairs")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "pairs": [
                    {
                        "from": row.source,
                        "to": row.target,
                        "moves": row.moves,
                        "quantity": row.quantity.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing has been transferred")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} pairs of places stock moves between")
    return 0
