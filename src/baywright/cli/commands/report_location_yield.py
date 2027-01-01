"""The location-yield page: what each shelf earned in storage money."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import location_yield


@report_group.command("location-yield")
@CSV_OPTION
@click.pass_obj
def location_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each location earned in storage money, the biggest earner first."""
    found = app.read(location_yield.by_location)
    return emit_report(
        app,
        headers=("LOCATION", "KIND", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000"),
        rows=[
            [
                entry.code,
                entry.kind,
                str(entry.charges),
                entry.quantity_days,
                entry.amount.format(),
                entry.yield_per_thousand.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {
                    "location": entry.code,
                    "kind": entry.kind,
                    "charges": entry.charges,
                    "unit_days": entry.quantity_days,
                    "charged": entry.amount.format(),
                    "per_thousand": entry.yield_per_thousand.format(),
                }
                for entry in found
            ],
        },
        empty="no storage charge has been priced yet",
        closing=lambda: (
            f"{len(found)} locations, "
            f"the best earner is {found[0].code} at {found[0].amount.format()}"
        ),
    )
