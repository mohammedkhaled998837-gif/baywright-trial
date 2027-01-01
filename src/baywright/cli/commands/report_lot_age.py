"""
How old each lot is, and how long it has left.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import lot_age


@report_group.command("lot-age")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@LOT_LIMIT
@click.option(
    "--sku",
    "sku",
    default=None,
    help="Only this item's lots, by SKU.",
)
@CSV_OPTION
@click.pass_obj
def lot_age_command(
    app: AppContext, as_of: str | None, limit: int | None, sku: str | None, csv_target: str | None
) -> int:
    """How old every lot holding stock is, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(lot_age.report, as_of=day, limit=limit, sku=sku)
    return emit_report(
        app,
        headers=("LOT", "SKU", "AGE_DAYS", "DAYS_LEFT", "QUANTITY"),
        rows=[
            [
                row.code,
                row.sku,
                str(row.age_days),
                "" if row.days_left is None else str(row.days_left),
                row.quantity.format(),
            ]
            for row in found.rows
        ],
        target=csv_target,
        label="lots",
        document=lambda: {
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
        },
        empty="no lot holds any stock",
        closing=lambda: (
            f"{len(found.rows)} lots holding {found.quantity.format()}, "
            f"{found.undated} with no expiry date"
        ),
    )
