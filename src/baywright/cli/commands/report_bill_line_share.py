"""The line-share page: what part of a month's money each source of charge is."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import bill_line_share


@report_group.command("bill-line-share")
@CSV_OPTION
@click.pass_obj
def bill_line_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of a month's bill lines, and of its money, each source of charge is."""
    found = app.read(bill_line_share.by_source)

    def closing() -> str:
        most = max(found, key=lambda pair: pair[0].lines)[0]
        return f"{len(found)} rows, {most.source} needs the most lines at {most.lines}"

    return emit_report(
        app,
        headers=("MONTH", "SOURCE", "LINES", "CHARGED", "SHARE %"),
        rows=[
            [row.month, row.source, str(row.lines), row.amount.format(), percent(share)]
            for row, share in found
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
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
