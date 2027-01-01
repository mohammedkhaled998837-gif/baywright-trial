"""The unreferenced-payments page: money nobody can match to a bank line."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import payment_no_reference


@report_group.command("payment-no-reference")
@CSV_OPTION
@click.pass_obj
def payment_no_reference_command(app: AppContext, csv_target: str | None) -> int:
    """Payments recorded without a reference, which nobody can match to a bank line."""
    found = app.read(payment_no_reference.missing)
    return emit_report(
        app,
        headers=("BILL", "AMOUNT", "PAID AT"),
        rows=[[row.invoice, row.amount.format(), row.paid_at] for row in found],
        target=csv_target,
        label="payments",
        document=lambda: {
            "count": len(found),
            "payments": [
                {
                    "bill": row.invoice,
                    "amount": row.amount.format(),
                    "paid_at": row.paid_at,
                }
                for row in found
            ],
        },
        empty="every payment carries a reference",
        closing=lambda: (
            f"{len(found)} payments without a reference, "
            f"{app.read(payment_no_reference.money).format()} unmatched"
        ),
    )
