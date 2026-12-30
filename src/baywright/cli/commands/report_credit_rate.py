"""The credit-rate page: how much of each month's billing had to be given back.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_rate

RATE_HEADERS = ("MONTH", "BILLED", "CREDITED", "CREDITED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("credit-rate")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How much of each month's billing was credited back."""
    found = app.read(credit_rate.by_month)
    rows = [
        [entry.month, entry.billed.format(), entry.credited.format(), _percent(entry.share)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=RATE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "billed": entry.billed.format(),
                        "credited": entry.credited.format(),
                        "share_basis_points": entry.share,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(RATE_HEADERS, rows))
    credited = sum(entry.credited.cents for entry in found)
    emit_line(f"{len(found)} months, {_money(credited)} credited back across them")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
