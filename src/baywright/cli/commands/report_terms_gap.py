"""The terms-gap page: the terms agreed against the terms the bills were issued on."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import terms_gap


@report_group.command("terms-gap")
@CSV_OPTION
@click.pass_obj
def terms_gap_command(app: AppContext, csv_target: str | None) -> int:
    """The terms each customer was given against the terms their bills allowed."""
    found = app.read(terms_gap.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "AGREED", "ALLOWED", "GAP"),
        rows=[[row.customer, str(row.agreed), str(row.allowed), str(row.gap)] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "agreed": row.agreed,
                    "allowed": row.allowed,
                    "gap": row.gap,
                }
                for row in found
            ],
        },
        empty="every bill was issued on the terms the customer was given",
        closing=lambda: (
            f"{len(found)} customers disagree with their terms, "
            f"{found[0].customer} by {found[0].gap} days"
        ),
    )
