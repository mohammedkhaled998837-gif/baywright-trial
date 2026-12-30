"""Changing what a location may hold, under the location group.

Its own module because the location commands already fill a page; the group object is imported
from there so the commands sit under ``bay location`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import location_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import location_mixing, locations


@location_group.command("mixing")
@click.argument("code")
@click.option("--mixed-items/--single-item", "mixed", default=None, help="May it hold two items?")
@click.pass_obj
def location_mixing_command(app: AppContext, code: str, mixed: bool | None) -> int:
    """Record whether a location may hold more than one item."""
    if mixed is None:
        place = app.read(lambda tx: locations.require_by_code(tx, code))
        answer = "allowed" if place.allow_mixed_items else "refused"
        if app.json_output:
            emit_json({"code": place.code, "mixed_items": place.allow_mixed_items})
        else:
            emit_line(f"{place.code}: mixing {answer}")
        return 0
    location_id = app.read(lambda tx: locations.require_by_code(tx, code).id)
    changed = app.write(location_mixing.set_mixed_items, location_id=location_id, allowed=mixed)
    if app.json_output:
        emit_json({"code": changed.code, "mixed_items": mixed})
        return 0
    emit_line(f"{changed.code}: mixing {changed.after}")
    return 0


@location_group.command("max-lots")
@click.argument("code")
@click.option("--lots", "lots", type=int, default=None, help="How many lots of one item it takes.")
@click.pass_obj
def location_max_lots_command(app: AppContext, code: str, lots: int | None) -> int:
    """Record how many lots of one item a location may hold."""
    if lots is None:
        place = app.read(lambda tx: locations.require_by_code(tx, code))
        if app.json_output:
            emit_json({"code": place.code, "max_lots": place.max_lots})
        else:
            emit_line(f"{place.code} takes {place.max_lots} lots")
        return 0
    location_id = app.read(lambda tx: locations.require_by_code(tx, code).id)
    changed = app.write(location_mixing.set_max_lots, location_id=location_id, lots=lots)
    if app.json_output:
        emit_json({"code": changed.code, "max_lots": lots})
        return 0
    emit_line(f"{changed.code} takes {changed.after} lots")
    return 0
