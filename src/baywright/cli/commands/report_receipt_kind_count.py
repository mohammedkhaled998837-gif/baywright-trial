"""The receipt-kinds page: how many kinds of item each receipt carried."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipt_kind_count


@report_group.command("receipt-kinds")
@CSV_OPTION
@click.pass_obj
def receipt_kinds_command(app: AppContext, csv_target: str | None) -> int:
    """How many kinds of item each receipt carried, month by month."""
    found = app.read(receipt_kind_count.by_month)

    def closing() -> str:
        top = max(found, key=lambda month: month.average_kinds)
        return f"{len(found)} months, {top.month} averaged {top.average_kinds} kinds a receipt"

    return emit_report(
        app,
        headers=("MONTH", "RECEIPTS", "KINDS", "AVERAGE KINDS"),
        rows=[
            [month.month, str(month.receipts), str(month.kinds), str(month.average_kinds)]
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
                    "kinds": month.kinds,
                    "average_kinds": month.average_kinds,
                }
                for month in found
            ],
        },
        empty="no receipt has been created yet",
        closing=closing,
    )
