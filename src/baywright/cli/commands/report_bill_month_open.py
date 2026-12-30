"""The month-open page: what is still owed from each month the warehouse billed for.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_month_open

MONTH_HEADERS = ("MONTH", "BILLS", "BILLED", "OPEN", "COLLECTED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("bill-month-open")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_month_open_command(app: AppContext, csv_target: str | None) -> int:
    """What each month of billing still owes, oldest month first."""
    found = app.read(bill_month_open.by_month)
    rows = [
        [
            entry.month,
            str(entry.bills),
            entry.billed.format(),
            entry.open.format(),
            _percent(entry.collected),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "open": app.read(bill_month_open.total_open).format(),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "billed": entry.billed.format(),
                        "open": entry.open.format(),
                        "collected_basis_points": entry.collected,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    owed = sum(entry.open.cents for entry in found)
    emit_line(f"{len(found)} months, {_money(owed)} still owed from them")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
