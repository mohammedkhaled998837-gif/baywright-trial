"""Correcting the note on a receipt, under the receipt group.

Its own module because the receipt commands already fill a page; the group object is imported
from there so the command sits under ``bay receipt`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import receipt_note, receiving


@receipt_group.command("note")
@click.argument("number")
@click.option("--note", "note", default=None, help="What happened at the door, in words.")
@click.option("--clear", "clear", is_flag=True, help="Remove the note: there is nothing to say.")
@click.pass_obj
def receipt_note_command(app: AppContext, number: str, note: str | None, clear: bool) -> int:
    """Record what happened at the door on a draft receipt, or clear it."""
    if note is not None and clear:
        raise click.UsageError("give --note or --clear, not both")
    if note is None and not clear:
        current = app.read(lambda tx: receiving.require_by_number(tx, number))
        if app.json_output:
            emit_json({"number": current.number, "note": current.note or ""})
        elif current.note:
            emit_line(f"{current.number}: {current.note}")
        else:
            emit_line(f"{current.number} has no note")
        return 0
    receipt_id = app.read(lambda tx: receiving.require_by_number(tx, number).id)
    changed = app.write(
        receipt_note.set_note,
        receipt_id=receipt_id,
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
