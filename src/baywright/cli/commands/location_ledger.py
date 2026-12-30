"""One location's movements, under the location group.

Its own module because the master-data commands already fills a page; the group object is
imported from there so the command sits under ``bay location`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import location_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import location_ledger

LEDGER_HEADERS = ("AT", "KIND", "QUANTITY", "BALANCE")


@location_group.command("ledger")
@click.argument("code")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def location_ledger_command(app: AppContext, code: str, csv_target: str | None) -> int:
    """Every move in and out of one location, with the quantity after each."""
    found = app.read(location_ledger.ledger, code=code)
    rows = [
        [move.at, move.kind, move.quantity.format(), move.balance_after.format()] for move in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LEDGER_HEADERS, rows=rows, target=csv_target, label="moves")
    if app.json_output:
        emit_json(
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
        )
        return 0
    if not found:
        emit_line("this location has not moved anything")
        return 0
    emit_line(render_table(LEDGER_HEADERS, rows))
    emit_line(f"{len(found)} moves")
    return 0
