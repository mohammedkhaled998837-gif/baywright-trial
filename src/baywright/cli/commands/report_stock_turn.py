"""The stock-turn page: how many times the holding passed through in a window.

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
from baywright.store import stock_turn

TURN_HEADERS = ("SKU", "NAME", "SHIPPED", "ON HAND", "TURNS A YEAR")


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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_turn_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """How fast each item's stock turns, the slowest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(stock_turn.report, as_of=day, window_days=window_days)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=TURN_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no active item is holding stock")
        return 0
    emit_line(render_table(TURN_HEADERS, rows))
    slow = found[0]
    emit_line(
        f"{len(found)} items, the slowest is {slow.sku} at "
        f"{'no shipments' if slow.turns is None else f'{slow.turns:.2f} turns a year'}"
    )
    return 0
