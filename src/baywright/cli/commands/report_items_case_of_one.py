"""The case-of-one page: items whose case size is one.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_case_of_one

EMPTY_HEADERS = ("SKU", "NAME")


@report_group.command("items-case-of-one")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_case_of_one_command(app: AppContext, csv_target: str | None) -> int:
    """Items whose case size is one, which is a case in name only."""
    found = app.read(items_case_of_one.items_with_case_of_one)
    rows = [[row.sku, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {"count": len(found), "items": [{"sku": row.sku, "name": row.name} for row in found]}
        )
        return 0
    if not found:
        emit_line("no active item has a case size of one")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} active items have a case size of one")
    return 0
