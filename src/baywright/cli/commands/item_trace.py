"""Every document naming one item, under the item group.

Its own module because the master-data commands already fills a page; the group object is
imported from there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_trace

TRACE_HEADERS = ("KIND", "NUMBER", "AT")


@item_group.command("trace")
@click.argument("sku")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_trace_command(app: AppContext, sku: str, csv_target: str | None) -> int:
    """Every document naming one item: deliveries, orders and lots, newest first."""
    found = app.read(item_trace.trace, sku=sku)
    rows = [[document.kind, document.number, document.at] for document in found]
    if csv_target is not None:
        return emit_csv(headers=TRACE_HEADERS, rows=rows, target=csv_target, label="documents")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "documents": [
                    {"kind": document.kind, "number": document.number, "at": document.at}
                    for document in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no document names this item")
        return 0
    emit_line(render_table(TRACE_HEADERS, rows))
    emit_line(f"{len(found)} documents name this item")
    return 0
