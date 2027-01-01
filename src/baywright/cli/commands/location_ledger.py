"""One location's movements, under the location group.

Its own module because the master-data commands already fills a page; the group object is
imported from there so the command sits under ``bay location`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import location_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import location_ledger

LEDGER_HEADERS = ("AT", "KIND", "QUANTITY", "BALANCE")


@location_group.command("ledger")
@click.argument("code")
@CSV_OPTION
@click.pass_obj
def location_ledger_command(app: AppContext, code: str, csv_target: str | None) -> int:
    """Every move in and out of one location, with the quantity after each."""
    found = app.read(location_ledger.ledger, code=code)
    rows = [
        [move.at, move.kind, move.quantity.format(), move.balance_after.format()] for move in found
    ]
    return emit_report(
        app,
        headers=LEDGER_HEADERS,
        rows=rows,
        target=csv_target,
        label="moves",
        document=lambda: (
            {
                "count": len(found),
                "moves": [
                    {
                        "at": move.at,
                        "kind": move.kind,
                        "quantity": move.quantity.format(),
                        "balance_after": move.balance_after.format(),
                    }
                    for move in found
                ],
            }
        ),
        empty="this location has not moved anything",
        closing=lambda: f"{len(found)} moves",
    )
