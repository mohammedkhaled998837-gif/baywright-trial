"""The concentration page: how much of the billed money comes from how few customers.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import concentration

SHARE_HEADERS = ("CUSTOMER", "INVOICES", "BILLED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("concentration")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def concentration_command(app: AppContext, csv_target: str | None) -> int:
    """Each customer's part of the billed money, the largest first."""
    found = app.read(concentration.shares)
    rows = [
        [row.customer, str(row.invoices), row.billed.format(), _percent(share)]
        for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SHARE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "billed": app.read(concentration.billed).format(),
                "customers": [
                    {
                        "customer": row.customer,
                        "invoices": row.invoices,
                        "billed": row.billed.format(),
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
    emit_line(render_table(SHARE_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} customers, the largest is {top.customer} at {_percent(top_share)}%")
    return 0
