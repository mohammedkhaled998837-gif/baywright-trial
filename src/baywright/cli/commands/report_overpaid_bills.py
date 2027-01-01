"""The overpaid-bills page: bills that were paid more than they came to."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import overpaid_bills


@report_group.command("overpaid-bills")
@CSV_OPTION
@click.pass_obj
def overpaid_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that were paid more than they came to, which is money owed back."""
    found = app.read(overpaid_bills.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "TOTAL", "RECEIVED", "EXCESS"),
        rows=[
            [
                row.customer,
                row.bill,
                row.total.format(),
                row.received.format(),
                row.excess.format(),
            ]
            for row in found
        ],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "customer": row.customer,
                    "bill": row.bill,
                    "total": row.total.format(),
                    "received": row.received.format(),
                    "excess": row.excess.format(),
                }
                for row in found
            ],
        },
        empty="no bill was paid more than it came to",
        closing=lambda: (
            f"{len(found)} bills overpaid, {app.read(overpaid_bills.money).format()} owed back"
        ),
    )
