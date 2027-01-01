"""The expired-but-available page: lots past their date nobody stopped."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lots_available_expired


@report_group.command("lots-available-expired")
@CSV_OPTION
@click.pass_obj
def lots_available_expired_command(app: AppContext, csv_target: str | None) -> int:
    """Available lots already past their date, which the allocator will still pick."""
    found = app.read(lots_available_expired.expired_available)
    return emit_report(
        app,
        headers=("LOT", "SKU", "EXPIRED ON", "UNITS"),
        rows=[[row.code, row.sku, row.expired_on, row.quantity.format()] for row in found],
        target=csv_target,
        label="lots",
        document=lambda: {
            "count": len(found),
            "lots": [
                {
                    "code": row.code,
                    "sku": row.sku,
                    "expired_on": row.expired_on,
                    "quantity": row.quantity.format(),
                }
                for row in found
            ],
        },
        empty="no available lot is past its date",
        closing=lambda: f"{len(found)} available lots are past their date",
    )
