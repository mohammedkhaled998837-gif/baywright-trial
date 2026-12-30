"""
The held lot page: what is standing under a hold and for how long.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lot_hold_aging

HEADERS = ("SKU", "LOT", "QUANTITY", "HELD ON", "DAYS", "REASON")


@report_group.command("lot-hold-aging")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count the hold against, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lot_hold_aging_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Held lots that still hold stock, the oldest hold first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(lot_hold_aging.report, as_of=day)
    rows = [
        [
            lot.sku,
            lot.lot_code,
            lot.quantity.format(),
            "" if lot.held_on is None else lot.held_on.isoformat(),
            "" if lot.days_held is None else str(lot.days_held),
            lot.reason,
        ]
        for lot in found.lots
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "lots": len(found.lots),
                "quantity": found.quantity.format(),
                "rows": [
                    {
                        "sku": lot.sku,
                        "lot": lot.lot_code,
                        "quantity": lot.quantity.format(),
                        "held_on": None if lot.held_on is None else lot.held_on.isoformat(),
                        "days_held": lot.days_held,
                        "reason": lot.reason,
                    }
                    for lot in found.lots
                ],
            }
        )
        return 0
    if not found.lots:
        emit_line("no held lot is holding any stock")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.lots)} lots on hold, {found.quantity.format()} standing")
    return 0
