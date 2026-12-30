"""The daily cash page: what arrived each day and what it came to in all.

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
from baywright.store import cash_days

DAY_HEADERS = ("DAY", "PAYMENTS", "AMOUNT", "RUNNING")


def _row(entry: cash_days.CashDay) -> list[str]:
    """One day as a row of the page."""
    return [entry.day.isoformat(), str(entry.count), entry.amount.format(), entry.running.format()]


@report_group.command("cash-days")
@click.option(
    "--since",
    "since",
    default=None,
    help="Only the days from this one on, YYYY-MM-DD.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def cash_days_command(app: AppContext, since: str | None, csv_target: str | None) -> int:
    """What money arrived each day, with the running total."""
    start = None if since is None else day_from_text(since, field="since")
    found = app.read(cash_days.report, since=start)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=DAY_HEADERS, rows=rows, target=csv_target, label="days")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "total": found[-1].running.format() if found else "0.00",
                "days": [
                    {
                        "day": entry.day.isoformat(),
                        "payments": entry.count,
                        "amount": entry.amount.format(),
                        "running": entry.running.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no money arrived in this window")
        return 0
    emit_line(render_table(DAY_HEADERS, rows))
    emit_line(f"{len(found)} days, {found[-1].running.format()} in all")
    return 0
