"""The wave command: one walk over several orders.

The plan is read-only, so the command prints the route and stops there: a picker
who runs it picks the orders one at a time with `bay pick`, and a wave nobody
runs leaves nothing behind.
"""

from __future__ import annotations

from datetime import datetime

import click

from baywright.cli.commands.orders import require_order
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.db.connection import Transaction
from baywright.store import allocation, waves
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store

WAVE_HEADERS = ("COORD", "LOCATION", "ITEM", "LOT", "QUANTITY", "ORDERS")


@click.group("wave")
def wave_group() -> None:
    """Waves: several orders picked in one walk."""


def _plan(tx: Transaction, *, numbers: tuple[str, ...], strategy: str, now: datetime) -> waves.Wave:
    """Plan the walk over the named orders."""
    order_ids = [require_order(tx, number).id for number in numbers]
    return waves.plan_wave(tx, order_ids=order_ids, strategy=allocation.Strategy(strategy), now=now)


@wave_group.command("plan")
@click.option(
    "--order",
    "numbers",
    multiple=True,
    required=True,
    help="Order number to include in the wave. Repeat for each order.",
)
@click.option(
    "--strategy",
    type=click.Choice([strategy.value for strategy in allocation.Strategy]),
    default=allocation.Strategy.FEFO.value,
    show_default=True,
    help="Take the soonest-expiring lot first, or the earliest-received one.",
)
@click.pass_obj
def wave_plan(app: AppContext, numbers: tuple[str, ...], strategy: str) -> int:
    """Plan one walk over several open orders, in aisle order."""
    database = app.require_database()
    wave = _plan(database.read(), numbers=numbers, strategy=strategy, now=app.clock.now())
    skus = item_store.skus_by_id(database.read())
    codes = {place.id: place.code for place in location_store.list_locations(database.read())}
    lots = {lot.id: lot.code for lot in lot_store.list_lots(database.read())}
    rows = [
        [
            stop.coordinate,
            codes.get(stop.location_id, stop.location_id),
            skus.get(stop.item_id, stop.item_id),
            lots.get(stop.lot_id or "", stop.lot_id or ""),
            stop.quantity.format(),
            ", ".join(stop.order_ids),
        ]
        for stop in wave.stops
    ]
    if app.json_output:
        emit_json(
            {
                "orders": list(wave.order_ids),
                "stops": [
                    {
                        "coordinate": stop.coordinate,
                        "location_id": stop.location_id,
                        "item_id": stop.item_id,
                        "lot_id": stop.lot_id,
                        "quantity": stop.quantity.format(),
                        "orders": list(stop.order_ids),
                    }
                    for stop in wave.stops
                ],
                "count": len(wave.stops),
                "shortage": wave.shortage.format(),
                "covered": wave.is_covered,
            }
        )
        return 0
    if wave.stops:
        emit_line(render_table(list(WAVE_HEADERS), rows))
    else:
        emit_line("nothing to pick for these orders")
    # A walk with no stops can still be short: the shelf held nothing, and saying
    # only "nothing to pick" would report an empty wave where the order is short.
    if not wave.is_covered:
        emit_line(f"short by {wave.shortage.format()}")
    return 0
