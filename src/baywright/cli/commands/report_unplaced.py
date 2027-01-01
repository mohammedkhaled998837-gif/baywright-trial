"""The dock page: what came in and has not been put away."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.quantity import Quantity
from baywright.store import unplaced


def _row(entry: unplaced.UnplacedStock) -> list[str]:
    """One dock line as a row of the page."""
    return [
        entry.sku,
        entry.name,
        entry.lot,
        entry.quantity.format(),
        "" if entry.arrived_on is None else entry.arrived_on.isoformat(),
        "" if entry.days_waiting is None else str(entry.days_waiting),
    ]


@report_group.command("unplaced")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to age the dock by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only the stock that has waited at least this many days.",
)
@CSV_OPTION
@click.pass_obj
def unplaced_command(
    app: AppContext, as_of: str | None, older_than: int | None, csv_target: str | None
) -> int:
    """What is still on the dock, the longest wait first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(unplaced.report, as_of=day)
    if older_than is not None:
        found = [row for row in found if (row.days_waiting or 0) >= older_than]

    def closing() -> str:
        total = Quantity(sum(entry.quantity.milli for entry in found))
        return f"{len(found)} lines waiting, {total.format()} in all"

    return emit_report(
        app,
        headers=("SKU", "NAME", "LOT", "QUANTITY", "ARRIVED", "DAYS WAITING"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="dock lines",
        document=lambda: {
            "as_of": day.isoformat(),
            "count": len(found),
            "quantity": Quantity(sum(entry.quantity.milli for entry in found)).format(),
            "lines": [
                {
                    "sku": entry.sku,
                    "name": entry.name,
                    "lot": entry.lot,
                    "quantity": entry.quantity.format(),
                    "arrived": (None if entry.arrived_on is None else entry.arrived_on.isoformat()),
                    "days_waiting": entry.days_waiting,
                }
                for entry in found
            ],
        },
        empty=f"nothing is waiting on the dock as of {day.isoformat()}",
        closing=closing,
    )
