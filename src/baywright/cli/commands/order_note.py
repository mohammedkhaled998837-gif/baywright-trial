"""Correcting the note on an order, under the order group.

Its own module because the order commands already fill a page; the group object is imported from
there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, emit_note
from baywright.store import order_note, orders


@order_group.command("note")
@click.argument("number")
@click.option("--note", "note", default=None, help="What the next person needs to know.")
@click.option("--clear", "clear", is_flag=True, help="Remove the note: there is nothing to say.")
@click.pass_obj
def order_note_command(app: AppContext, number: str, note: str | None, clear: bool) -> int:
    """Record what the next person needs to know about an order, or clear it."""
    changing = change_requested("note", note, clear)
    order = app.read(lambda tx: orders.require_by_number(tx, number))
    if not changing:
        return emit_note(app, order.number, order.note or "", changed=False)
    changed = app.write(order_note.set_note, order_id=order.id, note=note)
    return emit_note(app, changed.number, changed.after, changed=True)
