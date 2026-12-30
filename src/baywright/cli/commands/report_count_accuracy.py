"""The count-accuracy page: which shelves keep disagreeing with the ledger.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import count_accuracy

ACCURACY_HEADERS = ("LOCATION", "COUNTS", "LINES", "SHORT", "OVER", "NET", "ACCURACY")


def _row(entry: count_accuracy.LocationAccuracy) -> list[str]:
    """One location as a row of the page."""
    return [
        entry.location,
        str(entry.counts),
        str(entry.lines),
        str(entry.short_lines),
        str(entry.over_lines),
        entry.net.format(),
        f"{entry.accuracy * 100:.1f}%",
    ]


@report_group.command("count-accuracy")
@click.option("--from", "period_start", required=True, help="First day, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def count_accuracy_command(
    app: AppContext, period_start: str, period_end: str, csv_target: str | None
) -> int:
    """How well each location's counts agreed with the ledger in a window."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    found = app.read(count_accuracy.report, period_start=start, period_end=end)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=ACCURACY_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "count": len(found),
                "locations": [
                    {
                        "location": entry.location,
                        "counts": entry.counts,
                        "lines": entry.lines,
                        "short": entry.short_lines,
                        "over": entry.over_lines,
                        "net": entry.net.format(),
                        "accuracy": round(entry.accuracy, 4),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no count was posted in this period")
        return 0
    emit_line(render_table(ACCURACY_HEADERS, rows))
    worst = found[0]
    emit_line(
        f"{len(found)} locations, the worst is {worst.location} at {worst.accuracy * 100:.1f}%"
    )
    return 0
