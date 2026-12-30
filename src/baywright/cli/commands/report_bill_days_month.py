"""The days-billed page: how many days each month's bills covered.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_days_month

DAYS_HEADERS = ("MONTH", "BILLS", "DAYS", "AVERAGE DAYS", "PER DAY")


@report_group.command("bill-days-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_days_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each month's bills covered, and what one day of them earned."""
    found = app.read(bill_days_month.by_month)
    rows = [
        [
            month.month,
            str(month.bills),
            str(month.days),
            str(month.average_days),
            month.per_day.format(),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DAYS_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "bills": month.bills,
                        "days": month.days,
                        "average_days": month.average_days,
                        "per_day": month.per_day.format(),
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(DAYS_HEADERS, rows))
    top = found[-1]
    emit_line(f"{len(found)} months, {top.month} earned {top.per_day.format()} a day")
    return 0
