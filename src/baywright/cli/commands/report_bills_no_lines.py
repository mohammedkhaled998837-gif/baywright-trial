"""The bare-bills page: live bills that carry no lines.

Its own module because the billing reports in :mod:`baywright.cli.commands.report_billing`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bills_no_lines

EMPTY_HEADERS = ("BILL", "PERIOD", "TOTAL")


@report_group.command("bills-no-lines")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bills_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Live bills that carry no lines, which is a number with nothing behind it."""
    found = app.read(bills_no_lines.bills)
    rows = [[bill.number, bill.period, bill.total.format()] for bill in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {"number": bill.number, "period": bill.period, "total": bill.total.format()}
                    for bill in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every live bill carries lines")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} live bills carry no lines")
    return 0
