"""The stock-turn page: how many times the holding passed through in a window."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import stock_turn


def _row(entry: stock_turn.TurnRow) -> list[str]:
    """One item as a row of the page."""
    return [
        entry.sku,
        entry.name,
        entry.shipped.format(),
        entry.on_hand.format(),
        "" if entry.turns is None else f"{entry.turns:.2f}",
    ]


@report_group.command("stock-turn")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day the window ends on, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--days",
    "window_days",
    type=int,
    default=stock_turn.DEFAULT_WINDOW_DAYS,
    show_default=True,
    help="How many days back the shipments are counted over.",
)
@CSV_OPTION
@click.pass_obj
def stock_turn_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """How fast each item's stock turns, the slowest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(stock_turn.report, as_of=day, window_days=window_days)

    def closing() -> str:
        slow = found[0]
        return (
            f"{len(found)} items, the slowest is {slow.sku} at "
            f"{'no shipments' if slow.turns is None else f'{slow.turns:.2f} turns a year'}"
        )

    return emit_report(
        app,
        headers=("SKU", "NAME", "SHIPPED", "ON HAND", "TURNS A YEAR"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "as_of": day.isoformat(),
            "window_days": window_days,
            "count": len(found),
            "items": [
                {
                    "sku": entry.sku,
                    "name": entry.name,
                    "shipped": entry.shipped.format(),
                    "on_hand": entry.on_hand.format(),
                    "turns": entry.turns,
                }
                for entry in found
            ],
        },
        empty="no active item is holding stock",
        closing=closing,
    )
