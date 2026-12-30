"""The dispute-share page: what part of each customer's billing ended up disputed.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_dispute_share

DISPUTE_HEADERS = ("CUSTOMER", "ISSUED", "DISPUTED", "HELD", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("customer-dispute-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_dispute_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each customer's billing ended up disputed, and what it held back."""
    found = app.read(customer_dispute_share.by_customer)
    rows = [
        [
            row.customer,
            str(row.issued),
            str(row.disputed),
            row.held.format(),
            _percent(row.share_basis_points),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DISPUTE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "issued": row.issued,
                        "disputed": row.disputed,
                        "held": row.held.format(),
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
    emit_line(render_table(DISPUTE_HEADERS, rows))
    top = found[0]
    emit_line(
        f"{len(found)} customers, {top.customer} disputes {_percent(top.share_basis_points)}%"
    )
    return 0
