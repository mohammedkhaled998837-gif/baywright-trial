"""The settings page: which customers nobody has assessed yet.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import settings_gaps

GAP_HEADERS = ("CUSTOMER", "NAME", "MISSING")


def _row(entry: settings_gaps.CustomerGaps) -> list[str]:
    """One customer as a row of the page."""
    return [entry.customer, entry.name, ", ".join(entry.missing)]


@report_group.command("settings-gaps")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def settings_gaps_command(app: AppContext, csv_target: str | None) -> int:
    """Which customers have no limit, no terms or no late-fee policy recorded."""
    found = app.read(settings_gaps.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=GAP_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "missing": entry.missing,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every customer has a limit, terms and a late-fee policy recorded")
        return 0
    emit_line(render_table(GAP_HEADERS, rows))
    emit_line(f"{len(found)} customers have something nobody agreed")
    return 0
