"""
The aging page: how long stock has waited for a shelf, in bands.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import chase_aging

HEADERS = ("BAND", "LINES", "QUANTITY")


@report_group.command("chase-aging")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the bands as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def chase_aging_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """How long the stock still waiting for a shelf has been waiting."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(chase_aging.report, as_of=day)
    rows = [[band.label, str(band.lines), band.quantity.format()] for band in found.bands]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="bands")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "lines": found.lines,
                "quantity": found.quantity.format(),
                "worst": found.worst,
                "bands": [
                    {"label": band.label, "lines": band.lines, "quantity": band.quantity.format()}
                    for band in found.bands
                ],
            }
        )
        return 0
    emit_line(render_table(HEADERS, rows))
    if not found.lines:
        emit_line("nothing is waiting for a shelf")
        return 0
    emit_line(
        f"{found.lines} lines waiting, {found.quantity.format()} in total, oldest {found.worst}"
    )
    return 0
