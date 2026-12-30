"""Moving stock between locations, under the stock group.

Its own module because the movement commands already fills a page; the group object is
imported from there so the command sits under ``bay stock`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.movements import stock_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, lots, partners, stock_transfer


@stock_group.command("move")
@click.option("--item", "sku", required=True, help="Item SKU.")
@click.option(
    "--quantity", "quantity_text", required=True, help="How much to move, for example 12."
)
@click.option("--from", "source_code", required=True, help="Location the stock leaves.")
@click.option("--to", "target_code", required=True, help="Location the stock arrives in.")
@click.option("--lot", "lot_code", default=None, help="Lot code, when the stock carries one.")
@click.option("--note", "note", default=None, help="Why the stock is moving.")
@click.option("--customer", help="Owner of the stock when several customers share a lot.")
@click.pass_obj
def stock_move_command(
    app: AppContext,
    sku: str,
    customer: str | None,
    quantity_text: str,
    source_code: str,
    target_code: str,
    lot_code: str | None,
    note: str | None,
) -> int:
    """Move stock from one location to another, writing both legs of the move."""
    quantity = Quantity.parse(quantity_text)

    def resolve(tx: Transaction) -> tuple[str, str | None]:
        item = items.require_by_sku(tx, sku)
        lot_id = None if lot_code is None else lots.resolve(tx, lot_code).id
        return item.id, lot_id

    item_id, lot_id = app.read(resolve)
    moved = app.write(
        stock_transfer.transfer,
        item_id=item_id,
        owner_id=None if customer is None else app.read(partners.require_by_code, code=customer).id,
        sku=sku,
        quantity=quantity,
        source_code=source_code,
        target_code=target_code,
        lot_id=lot_id,
        note=note,
    )
    if app.json_output:
        emit_json(
            {
                "sku": moved.sku,
                "quantity": moved.quantity.format(),
                "from": moved.source,
                "to": moved.target,
            }
        )
        return 0
    emit_line(f"moved {moved.quantity.format()} {moved.sku} from {moved.source} to {moved.target}")
    return 0
