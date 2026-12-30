"""Copying a receipt into a new draft, under the receipt group.

Its own module because the receipt commands already fill a page; the group object is imported
from there so the command sits under ``bay receipt`` with the others.
"""

from __future__ import annotations

from datetime import datetime

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import receipt_copy


@receipt_group.command("copy")
@click.argument("source_number")
@click.option("--number", "number", required=True, help="Number for the new draft receipt.")
@click.option("--expected", "expected_text", default=None, help="Expected date, YYYY-MM-DD.")
@click.pass_obj
def receipt_copy_command(
    app: AppContext, source_number: str, number: str, expected_text: str | None
) -> int:
    """Copy one receipt's supplier and lines into a new draft, lots and dates included."""
    expected = None if expected_text is None else _day(expected_text)
    copied = app.write(
        receipt_copy.copy,
        source_number=source_number,
        number=number,
        expected_at=expected,
    )
    if app.json_output:
        emit_json({"number": copied.number, "source": copied.source, "lines": copied.lines})
        return 0
    emit_line(f"copied {copied.lines} lines from {copied.source} into {copied.number}")
    return 0


def _day(text: str) -> datetime:
    """Turn a calendar date into the last instant of that day, as the other documents do."""
    return expiry_from_date(text, field="expected")
