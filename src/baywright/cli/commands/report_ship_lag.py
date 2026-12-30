"""
How long packed orders wait before they leave.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import ship_lag

HEADERS = ("ORDER", "PACKED", "SHIPPED", "MINUTES")


@report_group.command("ship-lag")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=ship_lag.MAX_ROWS,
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
def ship_lag_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How long each packed order waited to leave, the longest first."""
    found = app.read(ship_lag.report, limit=limit)
    rows = [
        [
            row.number,
            row.packed_at.date().isoformat(),
            "" if row.shipped_at is None else row.shipped_at.date().isoformat(),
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
                        "packed_at": row.packed_at.isoformat(),
                        "shipped_at": None
                        if row.shipped_at is None
                        else row.shipped_at.isoformat(),
                        "minutes": row.minutes,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no order has been packed yet")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} packed orders, {found.waiting} still waiting to leave, "
        f"average {found.average} minutes"
    )
    return 0
