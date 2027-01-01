"""The repeat-credit page: bills that needed more than one credit note."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_repeat_bills


@report_group.command("credit-repeat-bills")
@CSV_OPTION
@click.pass_obj
def credit_repeat_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that needed more than one credit note, and what they have cost so far."""
    found = app.read(credit_repeat_bills.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "NOTES", "CREDITED"),
        rows=[[row.customer, row.bill, str(row.notes), row.credited.format()] for row in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "customer": row.customer,
                    "bill": row.bill,
                    "notes": row.notes,
                    "credited": row.credited.format(),
                }
                for row in found
            ],
        },
        empty="no bill has been credited more than once",
        closing=lambda: (
            f"{len(found)} bills credited more than once, "
            f"{app.read(credit_repeat_bills.money).format()} given back"
        ),
    )
