"""Correcting how long an item keeps, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import item_shelf_life, items


@item_group.command("shelf-life")
@click.argument("sku")
@click.option("--days", "days", type=int, default=None, help="Days the item keeps.")
@click.option("--clear", "clear", is_flag=True, help="Remove the shelf life: nothing dates it.")
@click.pass_obj
def item_shelf_life_command(app: AppContext, sku: str, days: int | None, clear: bool) -> int:
    """Record how long one unit keeps, or clear it when nothing dates the item."""
    if days is not None and clear:
        raise click.UsageError("give --days or --clear, not both")
    if days is None and not clear:
        current = app.read(lambda tx: items.require_by_sku(tx, sku))
        if app.json_output:
            emit_json({"sku": current.sku, "shelf_life_days": current.shelf_life_days})
        elif current.shelf_life_days is None:
            emit_line(f"{current.sku} has no shelf life")
        else:
            emit_line(f"{current.sku} keeps {current.shelf_life_days} days")
        return 0
    item_id = app.read(lambda tx: items.require_by_sku(tx, sku).id)
    changed = app.write(
        item_shelf_life.set_shelf_life,
        item_id=item_id,
        days=None if clear else days,
    )
    if app.json_output:
        emit_json({"sku": changed.sku, "shelf_life_days": changed.after})
        return 0
    if changed.after is None:
        emit_line(f"{changed.sku} has no shelf life now")
        return 0
    emit_line(f"{changed.sku} keeps {changed.after} days")
    return 0
