"""The zero-terms page: customers given no days to pay.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_zero_terms

EMPTY_HEADERS = ("CODE", "NAME")


@report_group.command("partners-zero-terms")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_zero_terms_command(app: AppContext, csv_target: str | None) -> int:
    """Customers whose terms are zero days, so every bill is late the next morning."""
    found = app.read(partners_zero_terms.customers)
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
        emit_line("no customer is on zero days")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} customers are on zero days")
    return 0
