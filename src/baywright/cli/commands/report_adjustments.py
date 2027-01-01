"""The adjustments page: what each customer's bill was changed by after it went out."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import adjustments


@report_group.command("adjustments")
@CSV_OPTION
@click.pass_obj
def adjustments_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's bill was changed by after it was issued, and the net of it."""
    found = app.read(adjustments.by_customer)

    def closing() -> str:
        changed = [entry for entry in found if entry.net.cents != 0]
        return f"{len(found)} customers, {len(changed)} whose bills changed after issue"

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLED", "FEES", "CREDITS", "WRITTEN OFF", "NET", "NET %"),
        rows=[
            [
                entry.customer,
                entry.billed.format(),
                entry.fees.format(),
                entry.credits.format(),
                entry.written_off.format(),
                entry.net.format(),
                percent(entry.share),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "net": app.read(adjustments.net).format(),
            "customers": [
                {
                    "customer": entry.customer,
                    "billed": entry.billed.format(),
                    "fees": entry.fees.format(),
                    "credits": entry.credits.format(),
                    "written_off": entry.written_off.format(),
                    "net": entry.net.format(),
                    "net_share_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
