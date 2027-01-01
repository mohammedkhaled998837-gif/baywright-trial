"""The place-traffic page: how many movements each place saw."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import location_move_count


@report_group.command("place-traffic")
@CSV_OPTION
@click.pass_obj
def place_traffic_command(app: AppContext, csv_target: str | None) -> int:
    """How many movements each place saw, and what part of the traffic it is."""
    found = app.read(location_move_count.by_location)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} places, {top.code} is {percent(top_share)}% of the traffic"

    return emit_report(
        app,
        headers=("LOCATION", "MOVES", "SHARE %"),
        rows=[[row.code, str(row.moves), percent(share)] for row, share in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {"location": row.code, "moves": row.moves, "share_basis_points": share}
                for row, share in found
            ],
        },
        empty="no stock has moved yet",
        closing=closing,
    )
