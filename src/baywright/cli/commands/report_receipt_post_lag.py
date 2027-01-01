"""
How long receipts wait between being written and being posted.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_LIMIT
from baywright.cli.render.report_tables import wait_table
from baywright.store import receipt_post_lag


@report_group.command("receipt-post-lag")
@RECEIPT_LIMIT
@CSV_OPTION
@click.pass_obj
def receipt_post_lag_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How long each receipt waited to post, the longest first."""
    found = app.read(receipt_post_lag.report, limit=limit)
    return wait_table(
        app,
        found,
        csv_target,
        headers=("RECEIPT", "OPENED", "POSTED", "MINUTES"),
        label="receipts",
        fields=("opened_at", "posted_at"),
        timestamps=lambda row: (row.opened_at, row.posted_at),
        empty="no receipt has been written yet",
        closing=lambda: (
            f"{len(found.rows)} receipts, "
            f"{found.waiting} still draft, average {found.average} minutes"
        ),
    )
