"""
Where one lot's stock sits, under the lot group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import lot_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import lot_placement

HEADERS = ("PLACE", "QUANTITY")


@lot_group.command("placement")
@click.argument("code")
@click.pass_obj
def lot_placement_command(app: AppContext, code: str) -> int:
    """Where one lot's stock sits, and how much of it never reached a shelf."""
    found = app.read(lot_placement.placement, code=code)
    if app.json_output:
        emit_json(
            {
                "lot": found.code,
                "sku": found.sku,
                "status": found.status,
                "here": found.here.format(),
                "placed": found.placed.format(),
                "awaiting": found.awaiting.format(),
                "received": found.received.format(),
                "shelves": found.shelves,
                "places": [
                    {"code": place.code, "quantity": place.quantity.format()}
                    for place in found.places
                ],
            }
        )
        return 0
    emit_line(f"{found.code} of {found.sku}, {found.status}")
    if found.places:
        emit_line(
            render_table(
                HEADERS,
                [[place.code, place.quantity.format()] for place in found.places],
            )
        )
    else:
        emit_line("this lot holds no stock anywhere")
    here, placed, awaiting = found.here.format(), found.placed.format(), found.awaiting.format()
    emit_line(f"holds {here}, placed {placed}, awaiting {awaiting}")
    return 0
