"""The allocation command: which stock would answer an order, without moving it.

Allocation is a question, not an action. `bay allocate` prints the picks it would
make and the shortage it cannot cover, and changes nothing, so an operator can
compare the proposal with what they expect before anything leaves a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import require_order
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.cli.render.labels import label_maps
from baywright.cli.render.outbound_records import (
    ALLOCATION_HEADERS,
    allocation_dict,
    allocation_row,
)
from baywright.errors import EXIT_NEGATIVE
from baywright.store import allocation
from baywright.store import items as item_store


@click.command("allocate")
@click.argument("number")
@click.option(
    "--strategy",
    type=click.Choice([strategy.value for strategy in allocation.Strategy]),
    default=allocation.Strategy.FEFO.value,
    show_default=True,
    help="Take the soonest-expiring lot first, or the earliest-received one.",
)
@click.pass_obj
def allocate_command(app: AppContext, number: str, strategy: str) -> int:
    """Show the picks that would fill an order, and any shortage."""
    database = app.require_database()
    order = require_order(database.read(), number)
    plan = allocation.plan_order(
        database.read(),
        order_id=order.id,
        strategy=allocation.Strategy(strategy),
        now=app.clock.now(),
    )
    skus = item_store.skus_by_id(database.read())
    codes, lots = label_maps(database.read())
    picks = [pick for line in plan.lines for pick in line.picks]
    if app.json_output:
        emit_json(
            {
                "order": order.number,
                "strategy": plan.strategy.value,
                "picks": [allocation_dict(pick) for pick in picks],
                "shortage": plan.shortage.format(),
                "covered": plan.is_covered,
                "count": len(picks),
            }
        )
    else:
        rows = [
            allocation_row(
                pick,
                item_label=skus.get(pick.item_id),
                lot_label=lots.get(pick.lot_id or ""),
                location_label=codes.get(pick.location_id),
            )
            for pick in picks
        ]
        emit_line(render_table(ALLOCATION_HEADERS, rows) if rows else "nothing to pick")
        if not plan.is_covered:
            emit_line(f"short {plan.shortage.format()} units")
    return 0 if plan.is_covered else EXIT_NEGATIVE
