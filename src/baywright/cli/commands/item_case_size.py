"""Correcting how many units an item's case holds, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import item_case_size, items


@item_group.command("case-size")
@click.argument("sku")
@click.option("--units", "units", type=int, default=None, help="Units in one case.")
@click.option("--clear", "clear", is_flag=True, help="Remove the case size: nobody knows it.")
@click.pass_obj
def item_case_size_command(app: AppContext, sku: str, units: int | None, clear: bool) -> int:
    """Record how many units a case holds, or clear it when nobody knows."""
    if units is not None and clear:
        raise click.UsageError("give --units or --clear, not both")
    if units is None and not clear:
        current = app.read(lambda tx: items.require_by_sku(tx, sku))
        if app.json_output:
            emit_json({"sku": current.sku, "units_per_case": current.units_per_case})
        elif current.units_per_case is None:
            emit_line(f"{current.sku} has no case size")
        else:
            emit_line(f"{current.sku} holds {current.units_per_case} a case")
        return 0
    item_id = app.read(lambda tx: items.require_by_sku(tx, sku).id)
    changed = app.write(
        item_case_size.set_case_size,
        item_id=item_id,
        units=None if clear else units,
    )
    if app.json_output:
        emit_json({"sku": changed.sku, "units_per_case": changed.after})
        return 0
    if changed.after is None:
        emit_line(f"{changed.sku} has no case size now")
        return 0
    emit_line(f"{changed.sku} holds {changed.after} a case")
    return 0
