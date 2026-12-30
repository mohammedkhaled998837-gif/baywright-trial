"""
The counts opened and never finished.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import draft_counts

HEADERS = ("COUNT", "PLACE", "OPENED", "DAYS", "COUNTED", "LINES")


@report_group.command("draft-counts")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@click.option(
    "--limit",
    "limit",
    type=int,
    default=draft_counts.MAX_ROWS,
    show_default=True,
    help="How many counts to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def draft_counts_command(
    app: AppContext, as_of: str | None, limit: int, csv_target: str | None
) -> int:
    """Which counts are still open, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_counts.report, as_of=day, limit=limit)
    rows = [
        [
            row.number,
            row.place,
            row.opened_on.isoformat(),
            str(row.days),
            str(row.counted),
            str(row.lines),
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="counts")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("no count is open")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} counts still open, {found.lines} lines left to count, "
        f"{found.ready} ready to post"
    )
    return 0
