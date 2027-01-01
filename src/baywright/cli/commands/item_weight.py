"""Correcting what an item weighs, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.fields import item_measure
from baywright.store import item_weight


@item_group.command("weight")
@click.argument("sku")
@click.option("--grams", "grams", type=int, default=None, help="Unit weight in grams.")
@click.option("--clear", "clear", is_flag=True, help="Remove the weight: nobody weighed it.")
@click.pass_obj
def item_weight_command(app: AppContext, sku: str, grams: int | None, clear: bool) -> int:
    """Record what one unit of an item weighs, or clear it when nobody knows."""
    return item_measure(
        app,
        sku,
        "grams",
        grams,
        clear,
        field="weight_grams",
        read=lambda item: item.weight_grams,
        write=lambda item_id: app.write(item_weight.set_weight, item_id=item_id, grams=grams),
        missing="weight",
        describe=lambda amount: f" weighs {amount} g a unit",
    )
