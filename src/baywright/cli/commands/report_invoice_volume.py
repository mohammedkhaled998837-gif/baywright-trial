"""The billing-volume page: how many bills each month issued and what they carried."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import invoice_volume


@report_group.command("billing-volume")
@CSV_OPTION
@click.pass_obj
def invoice_volume_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month issued and what an average one carried."""
    found = app.read(invoice_volume.by_month)

    def closing() -> str:
        bills = sum(entry.bills for entry in found)
        return f"{len(found)} months, {bills} bills issued"

    return emit_report(
        app,
        headers=("MONTH", "BILLS", "CHARGED", "AVERAGE"),
        rows=[
            [entry.month, str(entry.bills), entry.charged.format(), entry.average.format()]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": entry.month,
                    "bills": entry.bills,
                    "charged": entry.charged.format(),
                    "average": entry.average.format(),
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
