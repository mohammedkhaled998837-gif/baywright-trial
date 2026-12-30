"""
One item's expiring stock, under the stock group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.movements import stock_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.quantity import Quantity
from baywright.store import expiry_soon

HEADERS = ("LOT", "PLACE", "QUANTITY", "EXPIRES", "DAYS")


@stock_group.command("expiry")
@click.argument("sku")
@click.option(
    "--days",
    "days",
    type=int,
    default=expiry_soon.DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look, in days.",
)
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@click.pass_obj
def stock_expiry_command(app: AppContext, sku: str, days: int, as_of: str | None) -> int:
    """One item's stock expiring inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_soon.report, as_of=day, within_days=days)
    rows = [row for row in found.rows if row.sku == sku]
    if app.json_output:
        emit_json(
            {
                "sku": sku,
                "within_days": days,
                "lots": len(rows),
                "quantity": _total(rows).format(),
                "rows": [
                    {
                        "lot": row.lot_code,
                        "place": row.place,
                        "quantity": row.quantity.format(),
                        "expires_on": row.expires_on.isoformat(),
                        "days_left": row.days_left,
                    }
                    for row in rows
                ],
            }
        )
        return 0
    if not rows:
        emit_line(f"{sku} has nothing expiring in the next {days} days")
        return 0
    emit_line(
        render_table(
            HEADERS,
            [
                [
                    row.lot_code,
                    row.place,
                    row.quantity.format(),
                    row.expires_on.isoformat(),
                    str(row.days_left),
                ]
                for row in rows
            ],
        )
    )
    emit_line(f"{sku}: {len(rows)} lots, {_total(rows).format()} expiring in {days} days")
    return 0


def _total(rows: list[expiry_soon.Expiring]) -> Quantity:
    """The quantity across the rows of one item."""
    total = Quantity.zero()
    for row in rows:
        total = total + row.quantity
    return total
