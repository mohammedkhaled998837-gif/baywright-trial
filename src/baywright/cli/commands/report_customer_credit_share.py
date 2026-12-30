"""The credit-share page: what part of each customer's billing was given back.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_credit_share

SHARE_HEADERS = ("CUSTOMER", "BILLED", "CREDITED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("customer-credit-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_credit_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each customer's billing was given back to them in credit notes."""
    found = app.read(customer_credit_share.by_customer)
    rows = [
        [
            row.customer,
            row.billed.format(),
            row.credited.format(),
            _percent(row.share_basis_points),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SHARE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "billed": row.billed.format(),
                        "credited": row.credited.format(),
                        "share_basis_points": row.share_basis_points,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(SHARE_HEADERS, rows))
    top = found[0]
    emit_line(
        f"{len(found)} customers, {top.customer} had {_percent(top.share_basis_points)}% given back"
    )
    return 0
