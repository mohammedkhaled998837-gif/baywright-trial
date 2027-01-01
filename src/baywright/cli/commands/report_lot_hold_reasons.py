"""
The hold reasons page: why stock keeps stopping.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lot_hold_reasons


@report_group.command("lot-hold-reasons")
@click.option(
    "--limit",
    "limit",
    type=click.IntRange(1, 500),
    default=None,
    help="How many lots to look through.",
)
@CSV_OPTION
@click.pass_obj
def lot_hold_reasons_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Why the held lots are held, the most stock first."""
    found = app.read(lot_hold_reasons.report, limit=limit)

    def closing() -> str:
        standing = found.quantity.format()
        return f"{len(found.reasons)} reasons, {found.lots} lots on hold, {standing} standing"

    return emit_report(
        app,
        headers=("REASON", "LOTS", "QUANTITY"),
        rows=[
            [reason.reason, str(reason.lots), reason.quantity.format()] for reason in found.reasons
        ],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "lots": found.lots,
            "quantity": found.quantity.format(),
            "reasons": [
                {
                    "reason": reason.reason,
                    "lots": reason.lots,
                    "quantity": reason.quantity.format(),
                }
                for reason in found.reasons
            ],
        },
        empty="no held lot is holding any stock",
        closing=closing,
    )
