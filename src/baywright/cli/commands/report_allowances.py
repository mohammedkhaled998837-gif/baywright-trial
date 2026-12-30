"""The allowances page: what was written off and credited, by the reason somebody wrote.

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
from baywright.money import sum_money
from baywright.store import allowances

ALLOWANCE_HEADERS = ("REASON", "WRITTEN OFF", "CREDITED", "WRITTEN OFF MONEY", "CREDITED MONEY")


def _row(entry: allowances.Allowance) -> list[str]:
    """One reason as a row of the page."""
    return [
        entry.reason,
        str(entry.written_off),
        str(entry.credited),
        entry.written_off_money.format(),
        entry.credited_money.format(),
    ]


@report_group.command("allowances")
@click.option(
    "--since",
    "since",
    default=None,
    help="Only what was given up or back since this day, YYYY-MM-DD.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def allowances_command(app: AppContext, since: str | None, csv_target: str | None) -> int:
    """What was written off and credited, grouped by the reason given."""
    start = None if since is None else day_from_text(since, field="since")
    found = app.read(allowances.report, since=start)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=ALLOWANCE_HEADERS, rows=rows, target=csv_target, label="reasons")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "total": sum_money([entry.total for entry in found]).format(),
                "reasons": [
                    {
                        "reason": entry.reason,
                        "written_off": entry.written_off,
                        "credited": entry.credited,
                        "written_off_money": entry.written_off_money.format(),
                        "credited_money": entry.credited_money.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing has been written off or credited")
        return 0
    emit_line(render_table(ALLOWANCE_HEADERS, rows))
    total = sum_money([entry.total for entry in found])
    emit_line(f"{len(found)} reasons, {total.format()} given up or back")
    return 0
