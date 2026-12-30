"""The item-spread page: how many shelves one item is scattered over.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_spread

SPREAD_HEADERS = ("SKU", "NAME", "LOCATIONS", "ON HAND", "SMALLEST")


def _row(entry: item_spread.SpreadItem) -> list[str]:
    """One item as a row of the page."""
    return [
        entry.sku,
        entry.name,
        str(entry.locations),
        entry.on_hand.format(),
        entry.smallest.format(),
    ]


@report_group.command("item-spread")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_spread_command(app: AppContext, csv_target: str | None) -> int:
    """Which items are scattered over the most shelves."""
    found = app.read(item_spread.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=SPREAD_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "scattered": sum(1 for entry in found if entry.scattered),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "locations": entry.locations,
                        "on_hand": entry.on_hand.format(),
                        "smallest": entry.smallest.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing is on a shelf")
        return 0
    emit_line(render_table(SPREAD_HEADERS, rows))
    scattered = sum(1 for entry in found if entry.scattered)
    emit_line(f"{len(found)} items, {scattered} of them over more than one shelf")
    return 0
