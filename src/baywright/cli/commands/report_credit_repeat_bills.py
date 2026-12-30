"""The repeat-credit page: bills that needed more than one credit note.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_repeat_bills

REPEAT_HEADERS = ("CUSTOMER", "BILL", "NOTES", "CREDITED")


@report_group.command("credit-repeat-bills")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_repeat_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that needed more than one credit note, and what they have cost so far."""
    found = app.read(credit_repeat_bills.bills)
    rows = [[row.customer, row.bill, str(row.notes), row.credited.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=REPEAT_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": row.customer,
                        "bill": row.bill,
                        "notes": row.notes,
                        "credited": row.credited.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been credited more than once")
        return 0
    emit_line(render_table(REPEAT_HEADERS, rows))
    total = app.read(credit_repeat_bills.money)
    emit_line(f"{len(found)} bills credited more than once, {total.format()} given back")
    return 0
