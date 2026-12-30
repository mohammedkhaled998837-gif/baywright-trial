"""The reorder page: what is at or below the level somebody said to buy at.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import reorder

REORDER_HEADERS = ("SKU", "NAME", "ON HAND", "REORDER AT", "SHORT BY")


def _row(entry: reorder.ReorderRow) -> list[str]:
    """One item as a row of the page."""
    return [
        entry.sku,
        entry.name,
        entry.on_hand.format(),
        entry.point.format(),
        entry.short.format(),
    ]


@report_group.command("reorder")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def reorder_command(app: AppContext, csv_target: str | None) -> int:
    """The items at or below their reorder level, the shortest first."""
    due, undecided = app.read(reorder.report)
    if csv_target is not None:
        return emit_csv(
            headers=REORDER_HEADERS,
            rows=[_row(entry) for entry in due],
            target=csv_target,
            label="items to reorder",
        )
    if app.json_output:
        emit_json(
            {
                "count": len(due),
                "undecided": undecided,
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "on_hand": entry.on_hand.format(),
                        "reorder_at": entry.point.format(),
                        "short_by": entry.short.format(),
                    }
                    for entry in due
                ],
            }
        )
        return 0
    if not due:
        emit_line("nothing is at its reorder level")
    else:
        emit_line(render_table(REORDER_HEADERS, [_row(entry) for entry in due]))
        emit_line(f"{len(due)} items to buy")
    if undecided:
        emit_line(f"{len(undecided)} active items have no reorder level: {', '.join(undecided)}")
    return 0
