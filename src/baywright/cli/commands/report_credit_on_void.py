"""The credit-on-void page: credits written against bills that were already voided.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_on_void

CREDIT_HEADERS = ("BILL", "REASON", "AMOUNT")


@report_group.command("credit-on-void")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_on_void_command(app: AppContext, csv_target: str | None) -> int:
    """Credits written against bills that were already voided."""
    found = app.read(credit_on_void.credits_on_void)
    rows = [[row.bill, row.reason, row.amount.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=CREDIT_HEADERS, rows=rows, target=csv_target, label="credits")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "credits": [
                    {"bill": row.bill, "reason": row.reason, "amount": row.amount.format()}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no credit has been written against a voided bill")
        return 0
    emit_line(render_table(CREDIT_HEADERS, rows))
    total = app.read(credit_on_void.money)
    emit_line(f"{len(found)} credits against voided bills, {total.format()} given back twice")
    return 0
