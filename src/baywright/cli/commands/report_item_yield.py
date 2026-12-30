"""The item-yield page: which items the storage money comes from.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_yield

YIELD_HEADERS = ("ITEM", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000")


@report_group.command("item-yield")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each item earned in storage money, the biggest earner first."""
    found = app.read(item_yield.by_item)
    rows = [
        [
            entry.sku,
            str(entry.charges),
            entry.quantity_days,
            entry.amount.format(),
            entry.yield_per_thousand.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=YIELD_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {
                        "item": entry.sku,
                        "charges": entry.charges,
                        "unit_days": entry.quantity_days,
                        "charged": entry.amount.format(),
                        "per_thousand": entry.yield_per_thousand.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no storage charge has been priced yet")
        return 0
    emit_line(render_table(YIELD_HEADERS, rows))
    best = found[0]
    emit_line(f"{len(found)} items, the best earner is {best.sku} at {best.amount.format()}")
    return 0
