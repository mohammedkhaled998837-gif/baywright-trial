"""The due-week page: what is due in the next week, the next month, and what is already late.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import due_week

BAND_HEADERS = ("WHEN", "BILLS", "OWED")


@report_group.command("due-week")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Count the days from this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def due_week_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What the open bills are due to bring in, banded by the day they are due."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(due_week.bands, as_of=today)
    rows = [[band.label, str(band.bills), band.amount.format()] for band in found]
    if csv_target is not None:
        return emit_csv(headers=BAND_HEADERS, rows=rows, target=csv_target, label="bands")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "next_seven_days": app.read(due_week.next_days, as_of=today).format(),
                "bands": [
                    {"when": band.label, "bills": band.bills, "owed": band.amount.format()}
                    for band in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no dated bill is open")
        return 0
    emit_line(render_table(BAND_HEADERS, rows))
    coming = app.read(due_week.next_days, as_of=today)
    emit_line(f"{len(found)} bands, {coming.format()} due inside the next seven days")
    return 0
