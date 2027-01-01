"""The settings page: which customers nobody has assessed yet."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import settings_gaps


def _row(entry: settings_gaps.CustomerGaps) -> list[str]:
    """One customer as a row of the page."""
    return [entry.customer, entry.name, ", ".join(entry.missing)]


@report_group.command("settings-gaps")
@CSV_OPTION
@click.pass_obj
def settings_gaps_command(app: AppContext, csv_target: str | None) -> int:
    """Which customers have no limit, no terms or no late-fee policy recorded."""
    found = app.read(settings_gaps.report)
    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "MISSING"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "name": entry.name,
                    "missing": entry.missing,
                }
                for entry in found
            ],
        },
        empty="every customer has a limit, terms and a late-fee policy recorded",
        closing=lambda: f"{len(found)} customers have something nobody agreed",
    )
