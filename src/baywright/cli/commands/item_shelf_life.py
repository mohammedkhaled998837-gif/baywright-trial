"""Correcting how long an item keeps, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.fields import item_measure
from baywright.store import item_shelf_life


@item_group.command("shelf-life")
@click.argument("sku")
@click.option("--days", "days", type=int, default=None, help="Days the item keeps.")
@click.option("--clear", "clear", is_flag=True, help="Remove the shelf life: nothing dates it.")
@click.pass_obj
def item_shelf_life_command(app: AppContext, sku: str, days: int | None, clear: bool) -> int:
    """Record how long one unit keeps, or clear it when nothing dates the item."""
    return item_measure(
        app,
        sku,
        "days",
        days,
        clear,
        field="shelf_life_days",
        read=lambda item: item.shelf_life_days,
        write=lambda item_id: app.write(item_shelf_life.set_shelf_life, item_id=item_id, days=days),
        missing="shelf life",
        describe=lambda amount: f" keeps {amount} days",
    )
