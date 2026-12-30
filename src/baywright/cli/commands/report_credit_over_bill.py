"""The credit-over-bill page: bills credited back for more than they charged.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_over_bill

OVER_HEADERS = ("CUSTOMER", "BILL", "SUBTOTAL", "CREDITED", "EXCESS")


@report_group.command("credit-over-bill")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_over_bill_command(app: AppContext, csv_target: str | None) -> int:
    """Bills credited back for more than they charged."""
    found = app.read(credit_over_bill.bills)
    rows = [
        [
            row.customer,
            row.bill,
            row.subtotal.format(),
            row.credited.format(),
            row.excess.format(),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=OVER_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": row.customer,
                        "bill": row.bill,
                        "subtotal": row.subtotal.format(),
                        "credited": row.credited.format(),
                        "excess": row.excess.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill was credited beyond what it charged")
        return 0
    emit_line(render_table(OVER_HEADERS, rows))
    emit_line(f"{len(found)} bills credited beyond their charge")
    return 0
