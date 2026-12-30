"""The duplicate-payments page: payments recorded twice.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import duplicate_payments

DUPLICATE_HEADERS = ("BILL", "REFERENCE", "AMOUNT", "TIMES", "EXCESS")


@report_group.command("duplicate-payments")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def duplicate_payments_command(app: AppContext, csv_target: str | None) -> int:
    """Payments recorded twice against the same bill with the same reference."""
    found = app.read(duplicate_payments.payments_twice)
    rows = [
        [row.bill, row.reference, row.amount.format(), str(row.times), row.excess.format()]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DUPLICATE_HEADERS, rows=rows, target=csv_target, label="payments")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "payments": [
                    {
                        "bill": row.bill,
                        "reference": row.reference,
                        "amount": row.amount.format(),
                        "times": row.times,
                        "excess": row.excess.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment was recorded twice")
        return 0
    emit_line(render_table(DUPLICATE_HEADERS, rows))
    total = app.read(duplicate_payments.money)
    emit_line(f"{len(found)} repeated payments, {total.format()} counted twice")
    return 0
