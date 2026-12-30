"""The disputed-bills page: the bills being argued about, one row each.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import disputed_bills

BILL_HEADERS = ("CUSTOMER", "BILL", "PERIOD", "REASON", "TOTAL")


@report_group.command("disputed-bills")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def disputed_bills_command(app: AppContext, csv_target: str | None) -> int:
    """The bills being argued about, one row each, oldest argument first."""
    found = app.read(disputed_bills.bills)
    rows = [
        [bill.customer, bill.number, bill.period, bill.reason, bill.total.format()]
        for bill in found
    ]
    if csv_target is not None:
        return emit_csv(headers=BILL_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": bill.customer,
                        "number": bill.number,
                        "period": bill.period,
                        "reason": bill.reason,
                        "total": bill.total.format(),
                    }
                    for bill in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill is being argued about")
        return 0
    emit_line(render_table(BILL_HEADERS, rows))
    total = app.read(disputed_bills.money)
    emit_line(f"{len(found)} bills argued about, {total.format()} held back")
    return 0
