"""The shrinkage page: stock that left without a customer, and the notes left beside it.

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
from baywright.store import shrinkage

SHRINKAGE_HEADERS = ("SKU", "NAME", "LOST", "PUT BACK", "NET LOST")


@report_group.command("shrinkage")
@click.option("--from", "period_start", required=True, help="First day, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def shrinkage_command(
    app: AppContext, period_start: str, period_end: str, csv_target: str | None
) -> int:
    """What the warehouse lost to adjustments and corrections in a window."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    found = app.read(shrinkage.report, period_start=start, period_end=end)
    rows = [
        [
            entry.sku,
            entry.name,
            Quantity(entry.losses).format(),
            Quantity(entry.gains).format(),
            entry.net.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SHRINKAGE_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "count": len(found),
                "lost": Quantity(sum(entry.net.milli for entry in found)).format(),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "lost": Quantity(entry.losses).format(),
                        "put_back": Quantity(entry.gains).format(),
                        "net": entry.net.format(),
                        "notes": entry.notes,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing left the warehouse without a customer in this period")
        return 0
    emit_line(render_table(SHRINKAGE_HEADERS, rows))
    for entry in found:
        for note in entry.notes:
            emit_line(f"  {entry.sku}: {note}")
    lost = Quantity(sum(entry.net.milli for entry in found))
    emit_line(f"{len(found)} items, {lost.format()} lost in the period")
    return 0
