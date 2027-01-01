"""The daily cash page: what arrived each day and what it came to in all."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import cash_days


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
@CSV_OPTION
@click.pass_obj
def cash_days_command(app: AppContext, since: str | None, csv_target: str | None) -> int:
    """What money arrived each day, with the running total."""
    start = None if since is None else day_from_text(since, field="since")
    found = app.read(cash_days.report, since=start)
    return emit_report(
        app,
        headers=("DAY", "PAYMENTS", "AMOUNT", "RUNNING"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="days",
        document=lambda: {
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
        },
        empty="no money arrived in this window",
        closing=lambda: f"{len(found)} days, {found[-1].running.format()} in all",
    )
