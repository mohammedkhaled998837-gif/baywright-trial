"""The last-credit page: how long each customer has gone without a credit note."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customer_last_credit


@report_group.command("customer-last-credit")
@CSV_OPTION
@click.pass_obj
def customer_last_credit_command(app: AppContext, csv_target: str | None) -> int:
    """How long each customer has gone without a credit note."""
    found = app.read(customer_last_credit.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "LAST CREDITED", "DAYS BEHIND"),
        rows=[
            [
                row.customer,
                row.last_credited.isoformat() if row.last_credited is not None else "never",
                str(row.days_behind),
            ]
            for row in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "last_credited": (
                        row.last_credited.isoformat() if row.last_credited is not None else None
                    ),
                    "days_behind": row.days_behind,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, {found[0].customer} has gone {found[0].days_behind} days"
        ),
    )
