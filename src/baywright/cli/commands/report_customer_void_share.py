"""The void-share page: what part of each customer's bills was voided."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_void_share


@report_group.command("customer-void-share")
@CSV_OPTION
@click.pass_obj
def customer_void_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each customer's bills was voided, and what money that took off the book."""
    found = app.read(customer_void_share.by_customer)

    def closing() -> str:
        top = found[0]
        return (
            f"{len(found)} customers, {top.customer} had {percent(top.share_basis_points)}% voided"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "ISSUED", "VOIDED", "LOST", "SHARE %"),
        rows=[
            [
                row.customer,
                str(row.issued),
                str(row.voided),
                row.lost.format(),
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
                    "voided": row.voided,
                    "lost": row.lost.format(),
                    "share_basis_points": row.share_basis_points,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
