"""The due-week page: what is due in the next week, the next month, and what is already late."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import due_week


@report_group.command("due-week")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Count the days from this day, YYYY-MM-DD; today when left out.",
)
@CSV_OPTION
@click.pass_obj
def due_week_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What the open bills are due to bring in, banded by the day they are due."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(due_week.bands, as_of=today)

    def closing() -> str:
        coming = app.read(due_week.next_days, as_of=today)
        return f"{len(found)} bands, {coming.format()} due inside the next seven days"

    return emit_report(
        app,
        headers=("WHEN", "BILLS", "OWED"),
        rows=[[band.label, str(band.bills), band.amount.format()] for band in found],
        target=csv_target,
        label="bands",
        document=lambda: {
            "count": len(found),
            "as_of": today.isoformat(),
            "next_seven_days": app.read(due_week.next_days, as_of=today).format(),
            "bands": [
                {"when": band.label, "bills": band.bills, "owed": band.amount.format()}
                for band in found
            ],
        },
        empty="no dated bill is open",
        closing=closing,
    )
