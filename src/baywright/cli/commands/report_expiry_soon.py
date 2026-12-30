"""
The expiry page: stock that goes off soon and where it sits.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import expiry_soon

HEADERS = ("SKU", "LOT", "PLACE", "QUANTITY", "EXPIRES", "DAYS")


@report_group.command("expiry-soon")
@click.option(
    "--days",
    "days",
    type=int,
    default=expiry_soon.DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look, in days.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count from, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def expiry_soon_command(
    app: AppContext, days: int, as_of: str | None, csv_target: str | None
) -> int:
    """Stock expiring inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_soon.report, as_of=day, within_days=days)
    rows = [
        [
            row.sku,
            row.lot_code,
            row.place,
            row.quantity.format(),
            row.expires_on.isoformat(),
            str(row.days_left),
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "within_days": found.within_days,
                "lots": found.lots,
                "quantity": found.quantity.format(),
                "rows": [
                    {
                        "sku": row.sku,
                        "lot": row.lot_code,
                        "place": row.place,
                        "quantity": row.quantity.format(),
                        "expires_on": row.expires_on.isoformat(),
                        "days_left": row.days_left,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line(f"nothing expires in the next {found.within_days} days")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{found.lots} lots expire in the next {found.within_days} days, "
        f"{found.quantity.format()} in total"
    )
    return 0
