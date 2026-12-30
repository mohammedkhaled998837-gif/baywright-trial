"""The zero-limit page: customers allowed to owe nothing.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_credit_zero

EMPTY_HEADERS = ("CODE", "NAME")


@report_group.command("partners-credit-zero")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_credit_zero_command(app: AppContext, csv_target: str | None) -> int:
    """Customers whose credit limit is zero, so every order fails the check."""
    found = app.read(partners_credit_zero.customers)
    rows = [[row.code, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [{"code": row.code, "name": row.name} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("no customer is limited to zero")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} customers may owe nothing")
    return 0
