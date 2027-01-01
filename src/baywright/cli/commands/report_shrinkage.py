"""The shrinkage page: stock that left without a customer, and the notes left beside it."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.quantity import Quantity
from baywright.store import shrinkage


@report_group.command("shrinkage")
@click.option("--from", "period_start", required=True, help="First day, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@CSV_OPTION
@click.pass_obj
def shrinkage_command(
    app: AppContext, period_start: str, period_end: str, csv_target: str | None
) -> int:
    """What the warehouse lost to adjustments and corrections in a window."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    found = app.read(shrinkage.report, period_start=start, period_end=end)

    def closing() -> list[str]:
        notes = [f"  {entry.sku}: {note}" for entry in found for note in entry.notes]
        lost = Quantity(sum(entry.net.milli for entry in found))
        return [*notes, f"{len(found)} items, {lost.format()} lost in the period"]

    return emit_report(
        app,
        headers=("SKU", "NAME", "LOST", "PUT BACK", "NET LOST"),
        rows=[
            [
                entry.sku,
                entry.name,
                Quantity(entry.losses).format(),
                Quantity(entry.gains).format(),
                entry.net.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="items",
        document=lambda: {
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
        },
        empty="nothing left the warehouse without a customer in this period",
        closing=closing,
    )
