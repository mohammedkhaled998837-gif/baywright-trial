"""
How old each lot is, and how long it has left.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lot_age

HEADERS = ("LOT", "SKU", "AGE_DAYS", "DAYS_LEFT", "QUANTITY")


@report_group.command("lot-age")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@click.option(
    "--limit",
    "limit",
    type=int,
    default=lot_age.MAX_ROWS,
    show_default=True,
    help="How many lots to read.",
)
@click.option(
    "--sku",
    "sku",
    default=None,
    help="Only this item's lots, by SKU.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lot_age_command(
    app: AppContext, as_of: str | None, limit: int, sku: str | None, csv_target: str | None
) -> int:
    """How old every lot holding stock is, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(lot_age.report, as_of=day, limit=limit, sku=sku)
    rows = [
        [
            row.code,
            row.sku,
            str(row.age_days),
            "" if row.days_left is None else str(row.days_left),
            row.quantity.format(),
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "quantity": found.quantity.format(),
                "undated": found.undated,
                "lots": [
                    {
                        "code": row.code,
                        "sku": row.sku,
                        "age_days": row.age_days,
                        "days_left": row.days_left,
                        "quantity": row.quantity.format(),
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no lot holds any stock")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} lots holding {found.quantity.format()}, "
        f"{found.undated} with no expiry date"
    )
    return 0
