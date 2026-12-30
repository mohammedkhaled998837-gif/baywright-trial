"""
How much of one item to carry forward, under the stock group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.movements import stock_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, replenish


@stock_group.command("replenish")
@click.argument("sku")
@click.pass_obj
def stock_replenish_command(app: AppContext, sku: str) -> int:
    """How much of one item has to come forward to cover the open orders."""
    found = app.read(_for_item, sku=sku)
    if app.json_output:
        emit_json(
            {
                "sku": found.sku,
                "demand": found.demand.format(),
                "pickable": found.pickable.format(),
                "move": found.move.format(),
                "bulk": found.bulk.format(),
                "covered": found.covered,
            }
        )
        return 0
    if found.move.milli == 0:
        emit_line(f"{found.sku} needs nothing forward: {found.pickable.format()} on the face")
        return 0
    verdict = "bulk covers it" if found.covered else "bulk cannot cover it"
    emit_line(
        f"move {found.move.format()} of {found.sku} forward: "
        f"{found.demand.format()} wanted, {found.pickable.format()} on the face, "
        f"{found.bulk.format()} in bulk, {verdict}"
    )
    return 0


def _for_item(tx: Transaction, *, sku: str) -> replenish.ReplenishRow:
    """One item's replenishment line, with zeroes when its pick face already covers demand."""
    items.require_by_sku(tx, sku)
    for row in replenish.report(tx).rows:
        if row.sku == sku:
            return row
    return replenish.ReplenishRow(
        sku=sku,
        demand=Quantity.zero(),
        pickable=Quantity.zero(),
        bulk=Quantity.zero(),
    )
