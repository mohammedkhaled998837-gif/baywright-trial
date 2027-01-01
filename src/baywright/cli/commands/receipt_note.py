"""Correcting the note on a receipt, under the receipt group.

Its own module because the receipt commands already fill a page; the group object is imported
from there so the command sits under ``bay receipt`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, emit_note
from baywright.store import receipt_note, receiving


@receipt_group.command("note")
@click.argument("number")
@click.option("--note", "note", default=None, help="What happened at the door, in words.")
@click.option("--clear", "clear", is_flag=True, help="Remove the note: there is nothing to say.")
@click.pass_obj
def receipt_note_command(app: AppContext, number: str, note: str | None, clear: bool) -> int:
    """Record what happened at the door on a draft receipt, or clear it."""
    changing = change_requested("note", note, clear)
    receipt = app.read(lambda tx: receiving.require_by_number(tx, number))
    if not changing:
        return emit_note(app, receipt.number, receipt.note or "", changed=False)
    changed = app.write(receipt_note.set_note, receipt_id=receipt.id, note=note)
    return emit_note(app, changed.number, changed.after, changed=True)
