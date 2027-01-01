"""The held-but-ordering page: held customers still in the book."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import held_partners_ordered


@report_group.command("held-partners-ordered")
@CSV_OPTION
@click.pass_obj
def held_partners_ordered_command(app: AppContext, csv_target: str | None) -> int:
    """Customers on hold with orders still in the book, which will ship or fail quietly."""
    found = app.read(held_partners_ordered.held_with_orders)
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
        empty="no held customer has an order in the book",
        closing=lambda: f"{len(found)} held customers still have orders",
    )
