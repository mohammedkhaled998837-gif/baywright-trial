"""The split-payments page: bills that were paid in more than one payment."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import split_payments


@report_group.command("split-payments")
@CSV_OPTION
@click.pass_obj
def split_payments_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that were paid in more than one payment, and how long the paying took."""
    found = app.read(split_payments.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "PARTS", "DAYS", "RECEIVED"),
        rows=[
            [row.customer, row.bill, str(row.parts), str(row.days), row.received.format()]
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
                    "parts": row.parts,
                    "days": row.days,
                    "received": row.received.format(),
                }
                for row in found
            ],
        },
        empty="every bill was paid in one payment",
        closing=lambda: f"{len(found)} bills paid in parts, {found[0].bill} took {found[0].parts}",
    )
