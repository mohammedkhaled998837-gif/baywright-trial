"""The held-but-ordering page: held customers still in the book.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import held_partners_ordered

EMPTY_HEADERS = ("CODE", "NAME", "ORDERS")


@report_group.command("held-partners-ordered")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def held_partners_ordered_command(app: AppContext, csv_target: str | None) -> int:
    """Customers on hold with orders still in the book, which will ship or fail quietly."""
    found = app.read(held_partners_ordered.held_with_orders)
    rows = [[row.code, row.name, str(row.orders)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {"code": row.code, "name": row.name, "orders": row.orders} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no held customer has an order in the book")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} held customers still have orders")
    return 0
