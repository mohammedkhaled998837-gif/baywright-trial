"""The rate-drift page: which rate each month's charges were actually priced at.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import rate_drift

MONTH_HEADERS = ("MONTH", "KIND", "CHARGES", "LOWEST", "HIGHEST", "SPREAD", "CHARGED")


def _cents(cents: int) -> str:
    """Render a per-unit rate as money with two decimals."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"


@report_group.command("rate-drift")
@click.option(
    "--drift-only",
    "drift_only",
    is_flag=True,
    help="Only the months that were priced at more than one rate.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def rate_drift_command(app: AppContext, drift_only: bool, csv_target: str | None) -> int:
    """The lowest and highest rate each month's charges were priced at, by kind."""
    found = app.read(rate_drift.drifting if drift_only else rate_drift.months)
    rows = [
        [
            entry.month,
            entry.kind,
            str(entry.charges),
            _cents(entry.lowest_cents),
            _cents(entry.highest_cents),
            _cents(entry.spread),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "kind": entry.kind,
                        "charges": entry.charges,
                        "lowest": _cents(entry.lowest_cents),
                        "highest": _cents(entry.highest_cents),
                        "spread": _cents(entry.spread),
                        "charged": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no charge has been priced yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    drift = [entry for entry in found if entry.spread > 0]
    emit_line(f"{len(found)} months priced, {len(drift)} of them at more than one rate")
    return 0
