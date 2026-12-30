"""The pack command: confirm what is in the tote before it is shipped.

Packing is a person's check, so the command records the quantity that is actually
in staging against the order. Shipping asks for that record, which is what stops
an order leaving the building without anyone having confirmed its contents.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import require_order
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.store import packing


def _pack(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str
) -> packing.PackConfirmation:
    """Confirm the packed contents of the order with this number."""
    order = require_order(tx, number)
    return packing.pack(tx, ids=ids, clock=clock, actor=actor, order_id=order.id)


@click.command("pack")
@click.argument("number")
@click.pass_obj
def pack_command(app: AppContext, number: str) -> int:
    """Confirm that a picked order is packed and ready to ship."""
    confirmation = app.write(_pack, number=number)
    if app.json_output:
        emit_json(
            {
                "order": number,
                "quantity": confirmation.quantity.format(),
                "packed_at": confirmation.packed_at.isoformat(),
            }
        )
    else:
        emit_line(f"order {number} packed: {confirmation.quantity.format()} units confirmed")
    return 0
