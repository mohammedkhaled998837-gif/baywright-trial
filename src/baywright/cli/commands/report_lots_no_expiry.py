"""The undated-lots page: lots of a dated item with no expiry date."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lots_no_expiry


@report_group.command("lots-no-expiry")
@CSV_OPTION
@click.pass_obj
def lots_no_expiry_command(app: AppContext, csv_target: str | None) -> int:
    """Lots of a dated item with no expiry date, which is stock nothing can age."""
    found = app.read(lots_no_expiry.lots_without_expiry)
    return emit_report(
        app,
        headers=("LOT", "SKU", "RECEIVED AT"),
        rows=[[row.code, row.sku, row.received_at] for row in found],
        target=csv_target,
        label="lots",
        document=lambda: {
            "count": len(found),
            "lots": [
                {"code": row.code, "sku": row.sku, "received_at": row.received_at} for row in found
            ],
        },
        empty="every live lot of a dated item carries an expiry date",
        closing=lambda: f"{len(found)} lots of dated items carry no expiry date",
    )
