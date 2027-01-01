"""The credit-over-bill page: bills credited back for more than they charged."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_over_bill


@report_group.command("credit-over-bill")
@CSV_OPTION
@click.pass_obj
def credit_over_bill_command(app: AppContext, csv_target: str | None) -> int:
    """Bills credited back for more than they charged."""
    found = app.read(credit_over_bill.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "SUBTOTAL", "CREDITED", "EXCESS"),
        rows=[
            [
                row.customer,
                row.bill,
                row.subtotal.format(),
                row.credited.format(),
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
                    "subtotal": row.subtotal.format(),
                    "credited": row.credited.format(),
                    "excess": row.excess.format(),
                }
                for row in found
            ],
        },
        empty="no bill was credited beyond what it charged",
        closing=lambda: f"{len(found)} bills credited beyond their charge",
    )
