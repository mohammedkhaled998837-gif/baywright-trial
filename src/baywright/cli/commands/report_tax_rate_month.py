"""The tax-rate-by-month page: which rate each month was billed at.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import tax_rate_month

RATE_HEADERS = ("MONTH", "RATE %", "BILLS", "TAX")


@report_group.command("tax-rate-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def tax_rate_month_command(app: AppContext, csv_target: str | None) -> int:
    """Which tax rate each month was billed at, and what tax it produced."""
    found = app.read(tax_rate_month.by_month)
    rows = [[row.month, row.percent, str(row.bills), row.tax.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=RATE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": row.month,
                        "basis_points": row.basis_points,
                        "percent": row.percent,
                        "bills": row.bills,
                        "tax": row.tax.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(RATE_HEADERS, rows))
    seen = app.read(tax_rate_month.rates)
    emit_line(
        f"{len(found)} rows over {len(seen)} rates, from {seen[0] / 100:.2f}% to "
        f"{seen[-1] / 100:.2f}%"
    )
    return 0
