"""The rate-history page: every rate set, and whether anything was priced at it.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import rate_history

RATE_HEADERS = ("KIND", "RATE FOR", "RATE", "FROM", "CHARGES")


def _cents(cents: int) -> str:
    """Render a per-unit rate as money with two decimals."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"


@report_group.command("rate-history")
@click.option(
    "--unused",
    "unused_only",
    is_flag=True,
    help="Only the rates no charge was ever priced at.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def rate_history_command(app: AppContext, unused_only: bool, csv_target: str | None) -> int:
    """Every rate the warehouse set, with how many charges used it."""
    found = app.read(rate_history.unused if unused_only else rate_history.rates)
    rows = [
        [
            entry.kind,
            entry.rate_kind,
            _cents(entry.cents),
            entry.effective_from.isoformat(),
            str(entry.charges),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=RATE_HEADERS, rows=rows, target=csv_target, label="rates")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "rates": [
                    {
                        "kind": entry.kind,
                        "rate_for": entry.rate_kind,
                        "rate": _cents(entry.cents),
                        "from": entry.effective_from.isoformat(),
                        "charges": entry.charges,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no rate has been set yet")
        return 0
    emit_line(render_table(RATE_HEADERS, rows))
    quiet = sum(1 for entry in found if not entry.used)
    emit_line(f"{len(found)} rates, {quiet} of them never priced anything")
    return 0
