"""The occupancy page: how many places are actually holding stock.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import place_occupancy

PLACE_HEADERS = ("PLACES", "IN USE", "SHARE %")


@report_group.command("place-occupancy")
@click.pass_obj
def place_occupancy_command(app: AppContext) -> int:
    """How many of the warehouse's places are actually holding stock."""
    summary = app.read(place_occupancy.summary)
    share = summary.share_basis_points / 100
    if app.json_output:
        emit_json(
            {
                "places": summary.places,
                "in_use": summary.in_use,
                "share_basis_points": summary.share_basis_points,
            }
        )
        return 0
    if summary.places == 0:
        emit_line("no place has been created yet")
        return 0
    row = [str(summary.places), str(summary.in_use), f"{share:.1f}"]
    emit_line(render_table(PLACE_HEADERS, [row]))
    emit_line(f"{summary.in_use} of {summary.places} places hold stock, {share:.1f}% of them")
    return 0
