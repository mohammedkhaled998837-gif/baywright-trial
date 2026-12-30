"""The unused-suppliers page: suppliers no receipt names.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import suppliers_never_used

EMPTY_HEADERS = ("CODE", "NAME")


@report_group.command("suppliers-never-used")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def suppliers_never_used_command(app: AppContext, csv_target: str | None) -> int:
    """Suppliers no receipt names, which is a relationship that may not exist."""
    found = app.read(suppliers_never_used.suppliers_without_receipts)
    rows = [[row.code, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "suppliers": [{"code": row.code, "name": row.name} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every supplier has been received from")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} suppliers have never been received from")
    return 0
