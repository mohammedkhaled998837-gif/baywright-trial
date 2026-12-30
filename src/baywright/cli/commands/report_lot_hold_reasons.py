"""
The hold reasons page: why stock keeps stopping.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lot_hold_reasons

HEADERS = ("REASON", "LOTS", "QUANTITY")


@report_group.command("lot-hold-reasons")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=lot_hold_reasons.MAX_ROWS,
    show_default=True,
    help="How many lots to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lot_hold_reasons_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Why the held lots are held, the most stock first."""
    found = app.read(lot_hold_reasons.report, limit=limit)
    rows = [[reason.reason, str(reason.lots), reason.quantity.format()] for reason in found.reasons]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="reasons")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.reasons:
        emit_line("no held lot is holding any stock")
        return 0
    emit_line(render_table(HEADERS, rows))
    standing = found.quantity.format()
    emit_line(f"{len(found.reasons)} reasons, {found.lots} lots on hold, {standing} standing")
    return 0
