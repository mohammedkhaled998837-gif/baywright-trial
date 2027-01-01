"""The duplicate-payments page: payments recorded twice."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import duplicate_payments


@report_group.command("duplicate-payments")
@CSV_OPTION
@click.pass_obj
def duplicate_payments_command(app: AppContext, csv_target: str | None) -> int:
    """Payments recorded twice against the same bill with the same reference."""
    found = app.read(duplicate_payments.payments_twice)
    return emit_report(
        app,
        headers=("BILL", "REFERENCE", "AMOUNT", "TIMES", "EXCESS"),
        rows=[
            [row.bill, row.reference, row.amount.format(), str(row.times), row.excess.format()]
            for row in found
        ],
        target=csv_target,
        label="payments",
        document=lambda: {
            "count": len(found),
            "payments": [
                {
                    "bill": row.bill,
                    "reference": row.reference,
                    "amount": row.amount.format(),
                    "times": row.times,
                    "excess": row.excess.format(),
                }
                for row in found
            ],
        },
        empty="no payment was recorded twice",
        closing=lambda: (
            f"{len(found)} repeated payments, "
            f"{app.read(duplicate_payments.money).format()} counted twice"
        ),
    )
