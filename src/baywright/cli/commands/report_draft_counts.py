"""
The counts opened and never finished.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import COUNT_LIMIT, CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import draft_counts


@report_group.command("draft-counts")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@COUNT_LIMIT
@CSV_OPTION
@click.pass_obj
def draft_counts_command(
    app: AppContext, as_of: str | None, limit: int | None, csv_target: str | None
) -> int:
    """Which counts are still open, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_counts.report, as_of=day, limit=limit)
    return emit_report(
        app,
        headers=("COUNT", "PLACE", "OPENED", "DAYS", "COUNTED", "LINES"),
        rows=[
            [
                row.number,
                row.place,
                row.opened_on.isoformat(),
                str(row.days),
                str(row.counted),
                str(row.lines),
            ]
            for row in found.rows
        ],
        target=csv_target,
        label="counts",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "lines": found.lines,
            "ready": found.ready,
            "counts": [
                {
                    "number": row.number,
                    "place": row.place,
                    "opened_on": row.opened_on.isoformat(),
                    "days": row.days,
                    "lines": row.lines,
                    "counted": row.counted,
                }
                for row in found.rows
            ],
        },
        empty="no count is open",
        closing=lambda: (
            f"{len(found.rows)} counts still open, {found.lines} lines left to count, "
            f"{found.ready} ready to post"
        ),
    )
