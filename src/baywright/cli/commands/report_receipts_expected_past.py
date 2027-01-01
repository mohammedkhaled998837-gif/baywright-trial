"""The missing-deliveries page: receipts that were due and never arrived."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipts_expected_past


@report_group.command("receipts-expected-past")
@CSV_OPTION
@click.pass_obj
def receipts_expected_past_command(app: AppContext, csv_target: str | None) -> int:
    """Receipts that were due and were never received, which nobody is chasing."""
    found = app.read(receipts_expected_past.overdue_receipts)
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "EXPECTED ON", "DAYS LATE"),
        rows=[[row.number, row.supplier, row.expected_on, str(row.days_late)] for row in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "count": len(found),
            "receipts": [
                {
                    "number": row.number,
                    "supplier": row.supplier,
                    "expected_on": row.expected_on,
                    "days_late": row.days_late,
                }
                for row in found
            ],
        },
        empty="no receipt is past its expected date",
        closing=lambda: f"{len(found)} receipts are past their expected date",
    )
