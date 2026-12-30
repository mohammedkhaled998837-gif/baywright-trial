"""The void-rate page: how many of the bills issued were cancelled.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import void_rate

VOID_HEADERS = ("MONTH", "ISSUED", "VOIDED", "CHARGED", "VOIDED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("void-rate")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def void_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month issued and how many were cancelled."""
    found = app.read(void_rate.by_month)
    rows = [
        [
            entry.month,
            str(entry.issued),
            str(entry.voided),
            entry.charged.format(),
            _percent(entry.share),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=VOID_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "issued": entry.issued,
                        "voided": entry.voided,
                        "charged": entry.charged.format(),
                        "voided_basis_points": entry.share,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(VOID_HEADERS, rows))
    voided = sum(entry.voided for entry in found)
    issued = sum(entry.issued for entry in found)
    emit_line(f"{issued} bills issued, {voided} of them cancelled")
    return 0
