"""The unreferenced-payments page: money nobody can match to a bank line.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import payment_no_reference

MISSING_HEADERS = ("BILL", "AMOUNT", "PAID AT")


@report_group.command("payment-no-reference")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_no_reference_command(app: AppContext, csv_target: str | None) -> int:
    """Payments recorded without a reference, which nobody can match to a bank line."""
    found = app.read(payment_no_reference.missing)
    rows = [[row.invoice, row.amount.format(), row.paid_at] for row in found]
    if csv_target is not None:
        return emit_csv(headers=MISSING_HEADERS, rows=rows, target=csv_target, label="payments")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "payments": [
                    {
                        "bill": row.invoice,
                        "amount": row.amount.format(),
                        "paid_at": row.paid_at,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every payment carries a reference")
        return 0
    emit_line(render_table(MISSING_HEADERS, rows))
    total = app.read(payment_no_reference.money)
    emit_line(f"{len(found)} payments without a reference, {total.format()} unmatched")
    return 0
