"""The location-yield page: what each shelf earned in storage money.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import location_yield

YIELD_HEADERS = ("LOCATION", "KIND", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000")


@report_group.command("location-yield")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def location_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each location earned in storage money, the biggest earner first."""
    found = app.read(location_yield.by_location)
    rows = [
        [
            entry.code,
            entry.kind,
            str(entry.charges),
            entry.quantity_days,
            entry.amount.format(),
            entry.yield_per_thousand.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=YIELD_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no storage charge has been priced yet")
        return 0
    emit_line(render_table(YIELD_HEADERS, rows))
    best = found[0]
    emit_line(f"{len(found)} locations, the best earner is {best.code} at {best.amount.format()}")
    return 0
