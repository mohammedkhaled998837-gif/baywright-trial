"""The count-accuracy page: which shelves keep disagreeing with the ledger."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import count_accuracy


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
@CSV_OPTION
@click.pass_obj
def count_accuracy_command(
    app: AppContext, period_start: str, period_end: str, csv_target: str | None
) -> int:
    """How well each location's counts agreed with the ledger in a window."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    found = app.read(count_accuracy.report, period_start=start, period_end=end)

    def closing() -> str:
        worst = found[0]
        return (
            f"{len(found)} locations, the worst is {worst.location} at {worst.accuracy * 100:.1f}%"
        )

    return emit_report(
        app,
        headers=("LOCATION", "COUNTS", "LINES", "SHORT", "OVER", "NET", "ACCURACY"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="locations",
        document=lambda: {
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
        },
        empty="no count was posted in this period",
        closing=closing,
    )
