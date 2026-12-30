"""The slow-item page: what nobody has bought, and how long it has been.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.quantity import Quantity
from baywright.store import slow_items

SLOW_HEADERS = ("SKU", "NAME", "ON HAND", "LAST SHIPPED", "DAYS QUIET")


def _row(entry: slow_items.SlowItem) -> list[str]:
    """One slow item as a row of the page."""
    return [
        entry.sku,
        entry.name,
        entry.on_hand.format(),
        "never" if entry.last_shipped is None else entry.last_shipped.isoformat(),
        "" if entry.days_quiet is None else str(entry.days_quiet),
    ]


@report_group.command("slow-items")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the quiet by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--days",
    "window_days",
    type=int,
    default=slow_items.DEFAULT_WINDOW_DAYS,
    show_default=True,
    help="How long an item must have gone without shipping to count.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def slow_items_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """Which active items nobody has bought lately, the quietest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(slow_items.report, as_of=day, window_days=window_days)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=SLOW_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "window_days": window_days,
                "count": len(found),
                "quantity": Quantity(sum(entry.on_hand.milli for entry in found)).format(),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "on_hand": entry.on_hand.format(),
                        "last_shipped": (
                            None if entry.last_shipped is None else entry.last_shipped.isoformat()
                        ),
                        "days_quiet": entry.days_quiet,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line(f"every active item shipped inside {window_days} days")
        return 0
    emit_line(render_table(SLOW_HEADERS, rows))
    stock_total = Quantity(sum(entry.on_hand.milli for entry in found))
    emit_line(f"{len(found)} items nobody bought, {stock_total.format()} still on the shelf")
    return 0
