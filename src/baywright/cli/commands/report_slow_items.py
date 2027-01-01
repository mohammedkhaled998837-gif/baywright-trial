"""The slow-item page: what nobody has bought, and how long it has been."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.quantity import Quantity
from baywright.store import slow_items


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
@CSV_OPTION
@click.pass_obj
def slow_items_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """Which active items nobody has bought lately, the quietest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(slow_items.report, as_of=day, window_days=window_days)

    def closing() -> str:
        stock_total = Quantity(sum(entry.on_hand.milli for entry in found))
        return f"{len(found)} items nobody bought, {stock_total.format()} still on the shelf"

    return emit_report(
        app,
        headers=("SKU", "NAME", "ON HAND", "LAST SHIPPED", "DAYS QUIET"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: {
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
        },
        empty=f"every active item shipped inside {window_days} days",
        closing=closing,
    )
