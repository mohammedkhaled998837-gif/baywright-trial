"""The paid-share page: what part of the money received came from each customer.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_paid_share

PAID_HEADERS = ("CUSTOMER", "PAYMENTS", "RECEIVED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("customer-paid-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_paid_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the money received came from each customer."""
    found = app.read(customer_paid_share.by_customer)
    rows = [
        [row.customer, str(row.payments), row.received.format(), _percent(share)]
        for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=PAID_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "payments": row.payments,
                        "received": row.received.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has arrived yet")
        return 0
    emit_line(render_table(PAID_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} customers, {top.customer} is {_percent(top_share)}% of the cash")
    return 0
