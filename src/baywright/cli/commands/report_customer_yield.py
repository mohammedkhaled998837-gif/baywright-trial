"""The customer-yield page: what each customer is worth per bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_yield

YIELD_HEADERS = ("CUSTOMER", "BILLS", "CHARGED", "PER BILL")


@report_group.command("customer-yield")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's bills are worth, the largest bill first."""
    found = app.read(customer_yield.by_customer)
    rows = [
        [entry.customer, str(entry.bills), entry.charged.format(), entry.per_bill.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=YIELD_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "billed": app.read(customer_yield.book).format(),
                "customers": [
                    {
                        "customer": entry.customer,
                        "bills": entry.bills,
                        "charged": entry.charged.format(),
                        "per_bill": entry.per_bill.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(YIELD_HEADERS, rows))
    best = found[0]
    emit_line(
        f"{len(found)} customers, the largest bill is {best.customer} at {best.per_bill.format()}"
    )
    return 0
