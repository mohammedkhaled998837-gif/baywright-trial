"""The dispute-share page: what part of each customer's billing ended up disputed."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_dispute_share


@report_group.command("customer-dispute-share")
@CSV_OPTION
@click.pass_obj
def customer_dispute_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each customer's billing ended up disputed, and what it held back."""
    found = app.read(customer_dispute_share.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "ISSUED", "DISPUTED", "HELD", "SHARE %"),
        rows=[
            [
                row.customer,
                str(row.issued),
                str(row.disputed),
                row.held.format(),
                percent(row.share_basis_points),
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
                    "issued": row.issued,
                    "disputed": row.disputed,
                    "held": row.held.format(),
                    "share_basis_points": row.share_basis_points,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, "
            f"{found[0].customer} disputes {percent(found[0].share_basis_points)}%"
        ),
    )
