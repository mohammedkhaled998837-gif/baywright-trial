"""The terms-gap page: the terms agreed against the terms the bills were issued on.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import terms_gap

GAP_HEADERS = ("CUSTOMER", "AGREED", "ALLOWED", "GAP")


@report_group.command("terms-gap")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def terms_gap_command(app: AppContext, csv_target: str | None) -> int:
    """The terms each customer was given against the terms their bills allowed."""
    found = app.read(terms_gap.by_customer)
    rows = [[row.customer, str(row.agreed), str(row.allowed), str(row.gap)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=GAP_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "agreed": row.agreed,
                        "allowed": row.allowed,
                        "gap": row.gap,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every bill was issued on the terms the customer was given")
        return 0
    emit_line(render_table(GAP_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} customers disagree with their terms, {top.customer} by {top.gap} days")
    return 0
