"""
Where one item's stock sits, under the stock group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.movements import stock_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import item_places

HEADERS = ("PLACE", "KIND", "QUANTITY", "LOTS")


@stock_group.command("places")
@click.argument("sku")
@click.pass_obj
def stock_places_command(app: AppContext, sku: str) -> int:
    """Where one item's stock sits, place by place."""
    found = app.read(item_places.places, sku=sku)
    if app.json_output:
        emit_json(
            {
                "sku": found.sku,
                "name": found.name,
                "quantity": found.quantity.format(),
                "pickable": found.pickable.format(),
                "spread": found.spread,
                "places": [
                    {
                        "code": place.code,
                        "kind": place.kind,
                        "quantity": place.quantity.format(),
                        "lots": place.lots,
                    }
                    for place in found.places
                ],
            }
        )
        return 0
    if not found.places:
        emit_line(f"{found.sku} is in no place")
        return 0
    emit_line(
        render_table(
            HEADERS,
            [
                [place.code, place.kind, place.quantity.format(), str(place.lots)]
                for place in found.places
            ],
        )
    )
    emit_line(
        f"{found.sku} holds {found.quantity.format()} in {found.spread} places, "
        f"{found.pickable.format()} pickable"
    )
    return 0
