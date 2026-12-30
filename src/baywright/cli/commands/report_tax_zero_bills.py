"""The zero-tax page: bills that went out charged at no tax.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import tax_zero_bills

ZERO_HEADERS = ("CUSTOMER", "BILL", "PERIOD", "TOTAL")


@report_group.command("tax-zero-bills")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def tax_zero_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that went out charged at no tax at all, with the money they carried."""
    found = app.read(tax_zero_bills.bills)
    rows = [[bill.customer, bill.number, bill.period, bill.total.format()] for bill in found]
    if csv_target is not None:
        return emit_csv(headers=ZERO_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": bill.customer,
                        "number": bill.number,
                        "period": bill.period,
                        "total": bill.total.format(),
                    }
                    for bill in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been charged at no tax")
        return 0
    emit_line(render_table(ZERO_HEADERS, rows))
    total = app.read(tax_zero_bills.money)
    emit_line(f"{len(found)} bills at no tax, {total.format()} charged without it")
    return 0
