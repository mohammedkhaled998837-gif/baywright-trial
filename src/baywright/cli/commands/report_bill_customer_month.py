"""The customer-by-month page: how many bills each customer got each month.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_customer_month

MONTH_HEADERS = ("CUSTOMER", "MONTH", "BILLS", "CHARGED", "AVERAGE")


@report_group.command("bill-customer-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_customer_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer got each month, and what they came to."""
    found = app.read(bill_customer_month.by_customer)
    rows = [
        [
            row.customer,
            row.month,
            str(row.bills),
            row.charged.format(),
            row.average.format(),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "month": row.month,
                        "bills": row.bills,
                        "charged": row.charged.format(),
                        "average": row.average.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    top = found[0]
    emit_line(
        f"{len({row.customer for row in found})} customers, "
        f"{top.customer} billed most in {top.month}"
    )
    return 0
