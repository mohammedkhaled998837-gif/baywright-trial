"""The credit-by-month page: how much was credited back each month.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_month

CREDIT_HEADERS = ("MONTH", "NOTES", "CREDITED", "AVERAGE")


@report_group.command("credit-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_month_command(app: AppContext, csv_target: str | None) -> int:
    """How much was credited back each month, in how many notes, and what an average one was."""
    found = app.read(credit_month.by_month)
    rows = [
        [month.month, str(month.notes), month.credited.format(), month.average.format()]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CREDIT_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "notes": month.notes,
                        "credited": month.credited.format(),
                        "average": month.average.format(),
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no credit note has been written yet")
        return 0
    emit_line(render_table(CREDIT_HEADERS, rows))
    heaviest = app.read(credit_month.heaviest)
    if heaviest is None:
        emit_line(f"{len(found)} months, nothing has been credited back")
        return 0
    emit_line(f"{len(found)} months, {heaviest.month} gave back {heaviest.credited.format()}")
    return 0
