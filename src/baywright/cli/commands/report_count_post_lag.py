"""
How long counts wait between being opened and being posted.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import COUNT_LIMIT, CSV_OPTION
from baywright.cli.render.report_tables import wait_table
from baywright.store import count_post_lag


@report_group.command("count-post-lag")
@COUNT_LIMIT
@CSV_OPTION
@click.pass_obj
def count_post_lag_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How long each count waited to post, the longest first."""
    found = app.read(count_post_lag.report, limit=limit)
    return wait_table(
        app,
        found,
        csv_target,
        headers=("COUNT", "OPENED", "POSTED", "MINUTES"),
        label="counts",
        fields=("opened_at", "posted_at"),
        timestamps=lambda row: (row.opened_at, row.posted_at),
        empty="no count has been opened yet",
        closing=lambda: (
            f"{len(found.rows)} counts, {found.waiting} still open, average {found.average} minutes"
        ),
    )
