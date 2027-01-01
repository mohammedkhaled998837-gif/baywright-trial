"""The line-value page: what an average bill line is worth."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import line_value


@report_group.command("line-value")
@CSV_OPTION
@click.pass_obj
def line_value_command(app: AppContext, csv_target: str | None) -> int:
    """What an average bill line is worth, by source and by month."""
    found = app.read(line_value.by_source)

    def closing() -> str:
        top = max(found, key=lambda row: row.average.cents)
        return f"{len(found)} rows, {top.source} lines are worth {top.average.format()} on average"

    return emit_report(
        app,
        headers=("MONTH", "SOURCE", "LINES", "CHARGED", "AVERAGE"),
        rows=[
            [row.month, row.source, str(row.lines), row.amount.format(), row.average.format()]
            for row in found
        ],
        target=csv_target,
        label="sources",
        document=lambda: {
            "count": len(found),
            "sources": [
                {
                    "month": row.month,
                    "source": row.source,
                    "lines": row.lines,
                    "charged": row.amount.format(),
                    "average": row.average.format(),
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
