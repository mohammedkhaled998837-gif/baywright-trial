"""The storage-hold page: how long the stock behind each month's storage money sat."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import storage_hold


@report_group.command("storage-hold")
@CSV_OPTION
@click.pass_obj
def storage_hold_command(app: AppContext, csv_target: str | None) -> int:
    """How many days the stock behind each month's storage charges sat for."""
    found = app.read(storage_hold.months)

    def closing() -> str:
        longest = max(found, key=lambda entry: entry.dwell_days)
        return f"{len(found)} months, the longest dwell is {longest.dwell_days} days"

    return emit_report(
        app,
        headers=("MONTH", "CHARGES", "UNITS", "UNIT-DAYS", "DWELL DAYS", "CHARGED"),
        rows=[
            [
                entry.month,
                str(entry.charges),
                entry.units,
                entry.unit_days,
                str(entry.dwell_days),
                entry.amount.format(),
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
                    "units": entry.units,
                    "unit_days": entry.unit_days,
                    "dwell_days": entry.dwell_days,
                    "charged": entry.amount.format(),
                }
                for entry in found
            ],
        },
        empty="no storage charge has been priced yet",
        closing=closing,
    )
