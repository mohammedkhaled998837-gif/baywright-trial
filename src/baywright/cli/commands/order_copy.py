"""Copying an order into a new draft, under the order group.

Its own module because the order commands already fill a page; the group object is imported
from there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

from datetime import datetime

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import order_copy


@order_group.command("copy")
@click.argument("source_number")
@click.option("--number", "number", required=True, help="Number for the new draft order.")
@click.option("--requested", "requested_text", default=None, help="Requested date, YYYY-MM-DD.")
@click.pass_obj
def order_copy_command(
    app: AppContext, source_number: str, number: str, requested_text: str | None
) -> int:
    """Copy one order's customer and lines into a new draft, without its allocation or dates."""
    requested = None if requested_text is None else _day(requested_text)
    copied = app.write(
        order_copy.copy,
        source_number=source_number,
        number=number,
        requested_at=requested,
    )
    if app.json_output:
        emit_json({"number": copied.number, "source": copied.source, "lines": copied.lines})
        return 0
    emit_line(f"copied {copied.lines} lines from {copied.source} into {copied.number}")
    return 0


def _day(text: str) -> datetime:
    """Turn a calendar date into the last instant of that day, as the other documents do."""
    return expiry_from_date(text, field="requested")
