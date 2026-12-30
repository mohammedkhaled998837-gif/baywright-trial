"""The tax-month page: the tax the warehouse collected, month by month.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import tax_month

TAX_HEADERS = ("MONTH", "BILLS", "NET", "TAX", "TOTAL", "RATE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("tax-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def tax_month_command(app: AppContext, csv_target: str | None) -> int:
    """What each month billed before tax, the tax on it, and the total."""
    found = app.read(tax_month.by_month)
    rows = [
        [
            entry.month,
            str(entry.bills),
            entry.net.format(),
            entry.tax.format(),
            entry.total.format(),
            _percent(entry.rate),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=TAX_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "tax": app.read(tax_month.total).format(),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "net": entry.net.format(),
                        "tax": entry.tax.format(),
                        "total": entry.total.format(),
                        "rate_basis_points": entry.rate,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(TAX_HEADERS, rows))
    tax = sum(entry.tax.cents for entry in found)
    emit_line(f"{len(found)} months, {_money(tax)} collected in tax")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
