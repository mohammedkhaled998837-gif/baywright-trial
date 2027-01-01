"""The double-billed page: bills that cover the same days for the same customer."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import double_billed


@report_group.command("double-billed")
@CSV_OPTION
@click.pass_obj
def double_billed_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that cover the same days for the same customer, which is money billed twice."""
    found = app.read(double_billed.overlapping)

    def closing() -> str:
        top = found[0]
        return (
            f"{len(found)} pairs, {top.customer} was billed {top.first} and {top.second} for "
            f"{top.overlap_days} of the same days"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "FIRST", "SECOND", "FIRST PERIOD", "SECOND PERIOD", "DAYS", "MONEY"),
        rows=[
            [
                row.customer,
                row.first,
                row.second,
                row.first_period,
                row.second_period,
                str(row.overlap_days),
                row.money.format(),
            ]
            for row in found
        ],
        target=csv_target,
        label="pairs",
        document=lambda: {
            "count": len(found),
            "pairs": [
                {
                    "customer": row.customer,
                    "first": row.first,
                    "second": row.second,
                    "first_period": row.first_period,
                    "second_period": row.second_period,
                    "overlap_days": row.overlap_days,
                    "money": row.money.format(),
                }
                for row in found
            ],
        },
        empty="no customer has been billed twice for the same days",
        closing=closing,
    )
