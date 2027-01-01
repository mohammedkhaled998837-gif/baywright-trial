"""The handling-by-month page: the handling money split by month and kind."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import handling_kind_month


@report_group.command("handling-month")
@CSV_OPTION
@click.pass_obj
def handling_month_command(app: AppContext, csv_target: str | None) -> int:
    """How the handling money and the units moved split by month and kind."""
    found = app.read(handling_kind_month.by_month)

    def closing() -> str:
        kinds = len({row.kind for row in found})
        month_count = len({row.month for row in found})
        total = sum(row.amount.cents for row in found)
        return f"{kinds} kinds over {month_count} months, {format_cents(total)} charged"

    return emit_report(
        app,
        headers=("MONTH", "KIND", "DOCUMENTS", "UNITS", "CHARGED"),
        rows=[
            [row.month, row.kind, str(row.documents), str(row.units), row.amount.format()]
            for row in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": row.month,
                    "kind": row.kind,
                    "documents": row.documents,
                    "units": row.units,
                    "charged": row.amount.format(),
                }
                for row in found
            ],
        },
        empty="no handling charge has been priced yet",
        closing=closing,
    )
