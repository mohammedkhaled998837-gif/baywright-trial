"""The ship command: a picked order leaves the building.

Shipping is the last step of an order and the only one that reduces what the
warehouse holds. The command ships the whole order or refuses, and it says how
much left so the number on the paperwork and the number in the ledger match.
`--short` ships what staging holds and reports the shortfall, for an order the
operator has already decided to send incomplete.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import require_order
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.store import shipping


def _ship(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    allow_short: bool,
) -> shipping.Shipment:
    """Ship the order with this number."""
    order = require_order(tx, number)
    return shipping.ship(
        tx, ids=ids, clock=clock, actor=actor, order_id=order.id, allow_short=allow_short
    )


@click.command("ship")
@click.argument("number")
@click.option(
    "--short",
    "allow_short",
    is_flag=True,
    help="Ship what staging holds and report the rest as short.",
)
@click.pass_obj
def ship_command(app: AppContext, number: str, allow_short: bool) -> int:
    """Ship a picked order out of staging."""
    shipment = app.write(_ship, number=number, allow_short=allow_short)
    short = shipment.shortage.format()
    if app.json_output:
        emit_json(
            {
                "order": number,
                "shipped": shipment.quantity.format(),
                "moves": shipment.moves,
                "shortage": short,
            }
        )
    elif shipment.shortage.is_positive():
        emit_line(
            f"order {number} shipped short: {shipment.quantity.format()} units, {short} short"
        )
    else:
        emit_line(f"order {number} shipped: {shipment.quantity.format()} units")
    return 0
