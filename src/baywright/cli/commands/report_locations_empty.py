"""The empty-location page: space that is being paid for and not used."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.quantity import Quantity
from baywright.store import locations_empty


def _row(entry: locations_empty.EmptyLocation) -> list[str]:
    """One empty location as a row of the page."""
    return [entry.code, entry.kind, entry.capacity.format()]


@report_group.command("empty-locations")
@CSV_OPTION
@click.pass_obj
def empty_locations_command(app: AppContext, csv_target: str | None) -> int:
    """Which locations are holding nothing."""
    found = app.read(locations_empty.report)

    def closing() -> str:
        spare = Quantity(sum(entry.capacity.milli for entry in found))
        return f"{len(found)} empty locations, {spare.format()} of capacity spare"

    return emit_report(
        app,
        headers=("LOCATION", "KIND", "CAPACITY"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "capacity": Quantity(sum(entry.capacity.milli for entry in found)).format(),
            "locations": [
                {
                    "location": entry.code,
                    "kind": entry.kind,
                    "capacity": entry.capacity.format(),
                }
                for entry in found
            ],
        },
        empty="every location is holding something",
        closing=closing,
    )
