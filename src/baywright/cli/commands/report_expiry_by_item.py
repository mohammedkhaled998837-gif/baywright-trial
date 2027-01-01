"""
The expiry page by item: which items are about to go off.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import expiry_by_item, expiry_soon


@report_group.command("expiry-by-item")
@click.option(
    "--days",
    "days",
    type=int,
    default=expiry_soon.DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look, in days.",
)
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@CSV_OPTION
@click.pass_obj
def expiry_by_item_command(
    app: AppContext, days: int, as_of: str | None, csv_target: str | None
) -> int:
    """Which items expire inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_by_item.report, as_of=day, within_days=days)

    def closing() -> str:
        quantity = found.quantity.format()
        return f"{len(found.items)} items expiring in {found.within_days} days, {quantity} in total"

    return emit_report(
        app,
        headers=("SKU", "LOTS", "QUANTITY", "SOONEST"),
        rows=[
            [item.sku, str(item.lots), item.quantity.format(), item.soonest.isoformat()]
            for item in found.items
        ],
        target=csv_target,
        label="items",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "within_days": found.within_days,
            "quantity": found.quantity.format(),
            "items": [
                {
                    "sku": item.sku,
                    "lots": item.lots,
                    "quantity": item.quantity.format(),
                    "soonest": item.soonest.isoformat(),
                }
                for item in found.items
            ],
        },
        empty=f"nothing expires in the next {found.within_days} days",
        closing=closing,
    )
