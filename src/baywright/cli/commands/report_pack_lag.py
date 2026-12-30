"""
How long picked orders wait before they are packed.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import pack_lag

HEADERS = ("ORDER", "PICKED", "PACKED", "MINUTES")


@report_group.command("pack-lag")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=pack_lag.MAX_ROWS,
    show_default=True,
    help="How many orders to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def pack_lag_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How long each picked order waited to be packed, the longest first."""
    found = app.read(pack_lag.report, limit=limit)
    rows = [
        [
            row.number,
            row.picked_at.date().isoformat(),
            "" if row.packed_at is None else row.packed_at.date().isoformat(),
            "" if row.minutes is None else str(row.minutes),
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
                "waiting": found.waiting,
                "longest": found.longest,
                "average": found.average,
                "orders": [
                    {
                        "number": row.number,
                        "picked_at": row.picked_at.isoformat(),
                        "packed_at": None if row.packed_at is None else row.packed_at.isoformat(),
                        "minutes": row.minutes,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no order has been picked yet")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} picked orders, {found.waiting} still waiting to be packed, "
        f"average {found.average} minutes"
    )
    return 0
