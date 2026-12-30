"""Correcting the note on an order, under the order group.

Its own module because the order commands already fill a page; the group object is imported from
there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import order_note, orders


@order_group.command("note")
@click.argument("number")
@click.option("--note", "note", default=None, help="What the next person needs to know.")
@click.option("--clear", "clear", is_flag=True, help="Remove the note: there is nothing to say.")
@click.pass_obj
def order_note_command(app: AppContext, number: str, note: str | None, clear: bool) -> int:
    """Record what the next person needs to know about an order, or clear it."""
    if note is not None and clear:
        raise click.UsageError("give --note or --clear, not both")
    if note is None and not clear:
        current = app.read(lambda tx: orders.require_by_number(tx, number))
        if app.json_output:
            emit_json({"number": current.number, "note": current.note or ""})
        elif current.note:
            emit_line(f"{current.number}: {current.note}")
        else:
            emit_line(f"{current.number} has no note")
        return 0
    order_id = app.read(lambda tx: orders.require_by_number(tx, number).id)
    changed = app.write(
        order_note.set_note,
        order_id=order_id,
        note=None if clear else note,
    )
    if app.json_output:
        emit_json({"number": changed.number, "note": changed.after})
        return 0
    if not changed.after:
        emit_line(f"{changed.number} has no note now")
        return 0
    emit_line(f"{changed.number}: {changed.after}")
    return 0
