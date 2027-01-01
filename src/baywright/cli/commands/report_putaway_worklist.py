"""
The putaway worklist: what is still waiting for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import RECEIPT_SCAN_LIMIT, csv_option
from baywright.cli.render.report import emit_report
from baywright.store import putaway_worklist


@report_group.command("putaway-worklist")
@RECEIPT_SCAN_LIMIT
@click.option(
    "--sku",
    "sku",
    default=None,
    help="Only the waiting lines of this item, by SKU.",
)
@csv_option("lines")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@click.pass_obj
def putaway_worklist_command(
    app: AppContext, limit: int | None, as_of: str | None, sku: str | None, csv_target: str | None
) -> int:
    """Every posted receipt line still waiting to reach a shelf, oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(putaway_worklist.worklist, as_of=day, limit=limit, sku=sku)
    return emit_report(
        app,
        headers=("NUMBER", "POSTED", "AGE", "SKU", "LOT", "CLAIMED", "PLACED", "LEFT"),
        rows=[
            [
                line.number,
                line.posted_on.isoformat(),
                str(line.age_days),
                line.sku,
                line.lot_code or "-",
                line.claimed.format(),
                line.placed.format(),
                line.outstanding.format(),
            ]
            for line in found.lines
        ],
        target=csv_target,
        label="lines",
        document=lambda: {
            "receipts": found.receipts,
            "lines": len(found.lines),
            "outstanding": found.outstanding.format(),
            "oldest": found.oldest,
            "work": [
                {
                    "number": line.number,
                    "posted_on": line.posted_on.isoformat(),
                    "age_days": line.age_days,
                    "sku": line.sku,
                    "lot": line.lot_code,
                    "claimed": line.claimed.format(),
                    "placed": line.placed.format(),
                    "outstanding": line.outstanding.format(),
                }
                for line in found.lines
            ],
        },
        empty="every posted line has reached a shelf",
        closing=lambda: (
            f"{len(found.lines)} lines waiting, {found.outstanding.format()} in total, "
            f"oldest {found.oldest} days"
        ),
    )
