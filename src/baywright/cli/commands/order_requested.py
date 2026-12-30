"""Correcting the day a customer asked for, under the order group.

Its own module because the order commands already fill a page; the group object is imported from
there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import order_requested, orders


@order_group.command("requested")
@click.argument("number")
@click.option("--on", "on_text", default=None, help="Requested date, YYYY-MM-DD.")
@click.option("--clear", "clear", is_flag=True, help="Remove the date: nothing was promised.")
@click.pass_obj
def order_requested_command(app: AppContext, number: str, on_text: str | None, clear: bool) -> int:
    """Record the day a customer asked for, or clear it when nothing was promised."""
    if on_text is not None and clear:
        raise click.UsageError("give --on or --clear, not both")
    if on_text is None and not clear:
        current = app.read(lambda tx: orders.require_by_number(tx, number))
        requested = "" if current.requested_at is None else current.requested_at.date().isoformat()
        if app.json_output:
            emit_json({"number": current.number, "requested_on": requested})
        elif requested:
            emit_line(f"{current.number} is wanted on {requested}")
        else:
            emit_line(f"{current.number} has no requested date")
        return 0
    order_id = app.read(lambda tx: orders.require_by_number(tx, number).id)
    changed = app.write(
        order_requested.set_requested,
        order_id=order_id,
        requested_at=None if on_text is None else expiry_from_date(on_text, field="requested"),
    )
    if app.json_output:
        emit_json({"number": changed.number, "requested_on": changed.after})
        return 0
    if not changed.after:
        emit_line(f"{changed.number} has no requested date now")
        return 0
    emit_line(f"{changed.number} is wanted on {changed.after}")
    return 0
