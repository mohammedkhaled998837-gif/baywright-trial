"""The customer-tax page: which customers the collected tax comes from.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import tax_customer

TAX_HEADERS = ("CUSTOMER", "BILLS", "TAX", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("tax-customer")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def tax_customer_command(app: AppContext, csv_target: str | None) -> int:
    """Which customers the collected tax comes from, the largest first."""
    found = app.read(tax_customer.by_customer)
    rows = [
        [row.customer, str(row.bills), row.tax.format(), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=TAX_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "bills": row.bills,
                        "tax": row.tax.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(TAX_HEADERS, rows))
    top, top_share = found[0]
    share_text = _percent(top_share)
    emit_line(f"{len(found)} customers, the largest is {top.customer} at {share_text}% of the tax")
    return 0
