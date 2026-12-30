"""The pick command: commit an order's allocation into staging.

Picking is the point where a proposal becomes movement. The command refuses an
order the warehouse cannot cover before it writes anything, so a half-picked
order cannot exist by accident: either the whole order is in staging, or nothing
moved. `--short` is the operator accepting a partial pick: what the shelf has goes
to staging and the command reports what is missing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import require_order
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.store import allocation, picking
from baywright.store import locations as location_store


def _pick(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    strategy: str,
    allow_short: bool,
) -> tuple[picking.PickResult, str]:
    """Pick the order with this number and name the staging location it went to."""
    order = require_order(tx, number)
    result = picking.pick(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        order_id=order.id,
        strategy=allocation.Strategy(strategy),
        allow_short=allow_short,
    )
    return result, location_store.require(tx, result.staging_id).code


@click.command("pick")
@click.argument("number")
@click.option(
    "--strategy",
    type=click.Choice([strategy.value for strategy in allocation.Strategy]),
    default=allocation.Strategy.FEFO.value,
    show_default=True,
    help="Take the soonest-expiring lot first, or the earliest-received one.",
)
@click.option(
    "--short",
    "allow_short",
    is_flag=True,
    help="Pick what the shelf can cover and report the rest as short.",
)
@click.pass_obj
def pick_command(app: AppContext, number: str, strategy: str, allow_short: bool) -> int:
    """Pick an open order into the staging location."""
    result, staging = app.write(_pick, number=number, strategy=strategy, allow_short=allow_short)
    short = result.shortage.format()
    if app.json_output:
        emit_json(
            {"order": number, "staging": staging, "moved": result.moved.format(), "shortage": short}
        )
    elif result.shortage.is_positive():
        emit_line(
            f"order {number} picked short: {result.moved.format()} units into {staging}, "
            f"{short} short"
        )
    else:
        emit_line(f"order {number} picked: {result.moved.format()} units into {staging}")
    return 0
