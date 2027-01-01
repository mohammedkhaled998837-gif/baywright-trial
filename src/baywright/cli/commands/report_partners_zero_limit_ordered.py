"""The capped-but-ordering page: customers limited to zero still in the book."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_zero_limit_ordered


@report_group.command("partners-zero-limit-ordered")
@CSV_OPTION
@click.pass_obj
def partners_zero_limit_ordered_command(app: AppContext, csv_target: str | None) -> int:
    """Customers capped at zero with orders waiting, which will fail the exposure check."""
    found = app.read(partners_zero_limit_ordered.capped_with_orders)
    return emit_report(
        app,
        headers=("CODE", "NAME", "ORDERS"),
        rows=[[row.code, row.name, str(row.orders)] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {"code": row.code, "name": row.name, "orders": row.orders} for row in found
            ],
        },
        empty="no capped customer has an order in the book",
        closing=lambda: f"{len(found)} capped customers still have orders",
    )
