"""The odd-terms page: customers on terms nobody works in."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_odd_terms


@report_group.command("partners-odd-terms")
@CSV_OPTION
@click.pass_obj
def partners_odd_terms_command(app: AppContext, csv_target: str | None) -> int:
    """Customers on terms outside the usual set, whose bills fall on a day nobody chases."""
    found = app.read(partners_odd_terms.customers_on_odd_terms)
    return emit_report(
        app,
        headers=("CODE", "NAME", "DAYS"),
        rows=[[row.code, row.name, str(row.days)] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [{"code": row.code, "name": row.name, "days": row.days} for row in found],
        },
        empty="every customer is on terms somebody works in",
        closing=lambda: f"{len(found)} customers are on unusual terms",
    )
