"""Correcting what an item weighs, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import item_weight, items


@item_group.command("weight")
@click.argument("sku")
@click.option("--grams", "grams", type=int, default=None, help="Unit weight in grams.")
@click.option("--clear", "clear", is_flag=True, help="Remove the weight: nobody weighed it.")
@click.pass_obj
def item_weight_command(app: AppContext, sku: str, grams: int | None, clear: bool) -> int:
    """Record what one unit of an item weighs, or clear it when nobody knows."""
    if grams is not None and clear:
        raise click.UsageError("give --grams or --clear, not both")
    if grams is None and not clear:
        current = app.read(lambda tx: items.require_by_sku(tx, sku))
        if app.json_output:
            emit_json({"sku": current.sku, "weight_grams": current.weight_grams})
        elif current.weight_grams is None:
            emit_line(f"{current.sku} has no weight")
        else:
            emit_line(f"{current.sku} weighs {current.weight_grams} g a unit")
        return 0
    item_id = app.read(lambda tx: items.require_by_sku(tx, sku).id)
    changed = app.write(
        item_weight.set_weight,
        item_id=item_id,
        grams=None if clear else grams,
    )
    if app.json_output:
        emit_json({"sku": changed.sku, "weight_grams": changed.after})
        return 0
    if changed.after is None:
        emit_line(f"{changed.sku} has no weight now")
        return 0
    emit_line(f"{changed.sku} weighs {changed.after} g a unit")
    return 0
