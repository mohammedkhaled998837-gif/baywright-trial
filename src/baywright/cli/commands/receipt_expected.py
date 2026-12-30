"""Correcting the day a delivery is expected, under the receipt group.

Its own module because the receipt commands already fill a page; the group object is imported
from there so the command sits under ``bay receipt`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import receipt_expected, receiving


@receipt_group.command("expected")
@click.argument("number")
@click.option("--on", "on_text", default=None, help="Expected date, YYYY-MM-DD.")
@click.option("--clear", "clear", is_flag=True, help="Remove the date: nobody knows when it lands.")
@click.pass_obj
def receipt_expected_command(app: AppContext, number: str, on_text: str | None, clear: bool) -> int:
    """Record the day a draft delivery is expected, or clear it when nobody knows."""
    if on_text is not None and clear:
        raise click.UsageError("give --on or --clear, not both")
    if on_text is None and not clear:
        current = app.read(lambda tx: receiving.require_by_number(tx, number))
        expected = "" if current.expected_at is None else current.expected_at.date().isoformat()
        if app.json_output:
            emit_json({"number": current.number, "expected_on": expected})
        elif expected:
            emit_line(f"{current.number} is expected on {expected}")
        else:
            emit_line(f"{current.number} has no expected date")
        return 0
    receipt_id = app.read(lambda tx: receiving.require_by_number(tx, number).id)
    changed = app.write(
        receipt_expected.set_expected,
        receipt_id=receipt_id,
        expected_at=None if on_text is None else expiry_from_date(on_text, field="expected"),
    )
    if app.json_output:
        emit_json({"number": changed.number, "expected_on": changed.after})
        return 0
    if not changed.after:
        emit_line(f"{changed.number} has no expected date now")
        return 0
    emit_line(f"{changed.number} is expected on {changed.after}")
    return 0
