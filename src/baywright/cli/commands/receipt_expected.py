"""Correcting the day a delivery is expected, under the receipt group.

Its own module because the receipt commands already fill a page; the group object is imported
from there so the command sits under ``bay receipt`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, date_text, emit_field
from baywright.store import receipt_expected, receiving


@receipt_group.command("expected")
@click.argument("number")
@click.option("--on", "on_text", default=None, help="Expected date, YYYY-MM-DD.")
@click.option("--clear", "clear", is_flag=True, help="Remove the date: nobody knows when it lands.")
@click.pass_obj
def receipt_expected_command(app: AppContext, number: str, on_text: str | None, clear: bool) -> int:
    """Record the day a draft delivery is expected, or clear it when nobody knows."""
    changing = change_requested("on", on_text, clear)
    receipt = app.read(lambda tx: receiving.require_by_number(tx, number))
    if changing:
        changed = app.write(
            receipt_expected.set_expected,
            receipt_id=receipt.id,
            expected_at=None if on_text is None else expiry_from_date(on_text, field="expected"),
        )
        number, day = changed.number, changed.after
    else:
        number, day = receipt.number, date_text(receipt.expected_at)
    return emit_field(
        app,
        "number",
        number,
        "expected_on",
        day,
        changed=changing,
        missing="expected date",
        present=f" is expected on {day}",
    )
