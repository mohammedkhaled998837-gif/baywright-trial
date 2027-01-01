"""The storage-days page: how many unit-days the storage money bought."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.money import Money
from baywright.store import storage_days


@report_group.command("storage-days")
@CSV_OPTION
@click.pass_obj
def storage_days_command(app: AppContext, csv_target: str | None) -> int:
    """How many unit-days each month's storage charges priced, and what they earned."""
    found = app.read(storage_days.months)

    def closing() -> str:
        days = sum(entry.quantity_days_milli for entry in found)
        charged = Money(sum(entry.amount.cents for entry in found))
        total = storage_days.StorageMonth(
            month="", charges=len(found), quantity_days_milli=days, amount=charged
        )
        return f"{len(found)} months, {total.quantity_days} unit-days worth {charged.format()}"

    return emit_report(
        app,
        headers=("MONTH", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000"),
        rows=[
            [
                entry.month,
                str(entry.charges),
                entry.quantity_days,
                entry.amount.format(),
                entry.yield_per_thousand.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": entry.month,
                    "charges": entry.charges,
                    "unit_days": entry.quantity_days,
                    "charged": entry.amount.format(),
                    "per_thousand": entry.yield_per_thousand.format(),
                }
                for entry in found
            ],
        },
        empty="no storage charge has been priced yet",
        closing=closing,
    )
