"""The one-item-customers page: customers the catalogue never reached.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customers_one_item

EMPTY_HEADERS = ("CODE", "NAME", "SKU")


@report_group.command("customers-one-item")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customers_one_item_command(app: AppContext, csv_target: str | None) -> int:
    """Customers who only ever bought one item, which the catalogue never reached."""
    found = app.read(customers_one_item.customers_with_one_item)
    rows = [[row.code, row.name, row.sku] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {"code": row.code, "name": row.name, "sku": row.sku} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every customer has bought more than one item")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} customers have only ever bought one item")
    return 0
