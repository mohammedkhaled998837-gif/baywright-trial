"""The location-mix page: how many different items each location holds."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import location_mix


def _row(entry: location_mix.LocationMix) -> list[str]:
    """One location as a row of the page."""
    return [entry.code, entry.kind, str(entry.items), entry.quantity.format()]


@report_group.command("location-mix")
@CSV_OPTION
@click.pass_obj
def location_mix_command(app: AppContext, csv_target: str | None) -> int:
    """How many different items each location is holding."""
    found = app.read(location_mix.report)
    return emit_report(
        app,
        headers=("LOCATION", "KIND", "ITEMS", "QUANTITY"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {
                    "location": entry.code,
                    "kind": entry.kind,
                    "items": entry.items,
                    "quantity": entry.quantity.format(),
                }
                for entry in found
            ],
        },
        empty="no location is holding stock",
        closing=lambda: f"{len(found)} locations in use, the busiest holds {found[0].items} items",
    )
