"""Correcting the day a customer asked for, under the order group.

Its own module because the order commands already fill a page; the group object is imported from
there so the command sits under ``bay order`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.commands.orders import order_group
from baywright.cli.context import AppContext
from baywright.cli.fields import change_requested, date_text, emit_field
from baywright.store import order_requested, orders


@order_group.command("requested")
@click.argument("number")
@click.option("--on", "on_text", default=None, help="Requested date, YYYY-MM-DD.")
@click.option("--clear", "clear", is_flag=True, help="Remove the date: nothing was promised.")
@click.pass_obj
def order_requested_command(app: AppContext, number: str, on_text: str | None, clear: bool) -> int:
    """Record the day a customer asked for, or clear it when nothing was promised."""
    changing = change_requested("on", on_text, clear)
    order = app.read(lambda tx: orders.require_by_number(tx, number))
    if changing:
        changed = app.write(
            order_requested.set_requested,
            order_id=order.id,
            requested_at=None if on_text is None else expiry_from_date(on_text, field="requested"),
        )
        number, day = changed.number, changed.after
    else:
        number, day = order.number, date_text(order.requested_at)
    return emit_field(
        app,
        "number",
        number,
        "requested_on",
        day,
        changed=changing,
        missing="requested date",
        present=f" is wanted on {day}",
    )
