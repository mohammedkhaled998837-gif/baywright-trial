"""The transfer pairs: which places stock moves between."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import transfer_pairs


@report_group.command("transfer-pairs")
@CSV_OPTION
@click.pass_obj
def transfer_pairs_command(app: AppContext, csv_target: str | None) -> int:
    """Pairs of places stock keeps moving between, the busiest first."""
    found = app.read(transfer_pairs.pairs)
    return emit_report(
        app,
        headers=("FROM", "TO", "MOVES", "UNITS"),
        rows=[[row.source, row.target, str(row.moves), row.quantity.format()] for row in found],
        target=csv_target,
        label="pairs",
        document=lambda: {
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
        },
        empty="nothing has been transferred",
        closing=lambda: f"{len(found)} pairs of places stock moves between",
    )
