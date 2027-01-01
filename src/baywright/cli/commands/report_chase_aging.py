"""
The aging page: how long stock has waited for a shelf, in bands.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import csv_option
from baywright.cli.render.report import emit_report
from baywright.store import chase_aging


@report_group.command("chase-aging")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@csv_option("bands")
@click.pass_obj
def chase_aging_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """How long the stock still waiting for a shelf has been waiting."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(chase_aging.report, as_of=day)

    def closing() -> str:
        if not found.lines:
            return "nothing is waiting for a shelf"
        return (
            f"{found.lines} lines waiting, {found.quantity.format()} in total, oldest {found.worst}"
        )

    return emit_report(
        app,
        headers=("BAND", "LINES", "QUANTITY"),
        rows=[[band.label, str(band.lines), band.quantity.format()] for band in found.bands],
        target=csv_target,
        label="bands",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "lines": found.lines,
            "quantity": found.quantity.format(),
            "worst": found.worst,
            "bands": [
                {"label": band.label, "lines": band.lines, "quantity": band.quantity.format()}
                for band in found.bands
            ],
        },
        empty=None,
        closing=closing,
    )
