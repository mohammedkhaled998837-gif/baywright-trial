"""Every document naming one item, under the item group.

Its own module because the master-data commands already fills a page; the group object is
imported from there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import item_trace

TRACE_HEADERS = ("KIND", "NUMBER", "AT")


@item_group.command("trace")
@click.argument("sku")
@CSV_OPTION
@click.pass_obj
def item_trace_command(app: AppContext, sku: str, csv_target: str | None) -> int:
    """Every document naming one item: deliveries, orders and lots, newest first."""
    found = app.read(item_trace.trace, sku=sku)
    rows = [[document.kind, document.number, document.at] for document in found]
    return emit_report(
        app,
        headers=TRACE_HEADERS,
        rows=rows,
        target=csv_target,
        label="documents",
        document=lambda: (
            {
                "count": len(found),
                "documents": [
                    {"kind": document.kind, "number": document.number, "at": document.at}
                    for document in found
                ],
            }
        ),
        empty="no document names this item",
        closing=lambda: f"{len(found)} documents name this item",
    )
