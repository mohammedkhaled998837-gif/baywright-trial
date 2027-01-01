"""The receipt-lines page: how many lines each receipt carries."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipt_line_count


@report_group.command("receipt-lines")
@CSV_OPTION
@click.pass_obj
def receipt_lines_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines each receipt carried, month by month."""
    found = app.read(receipt_line_count.by_month)

    def closing() -> str:
        top = max(found, key=lambda month: month.average_lines)
        return f"{len(found)} months, {top.month} averaged {top.average_lines} lines a receipt"

    return emit_report(
        app,
        headers=("MONTH", "RECEIPTS", "LINES", "AVERAGE LINES"),
        rows=[
            [month.month, str(month.receipts), str(month.lines), str(month.average_lines)]
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": month.month,
                    "receipts": month.receipts,
                    "lines": month.lines,
                    "average_lines": month.average_lines,
                }
                for month in found
            ],
        },
        empty="no receipt has been created yet",
        closing=closing,
    )
