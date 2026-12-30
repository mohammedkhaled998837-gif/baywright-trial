"""Writing stock off, under the stock group.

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
from baywright.store import items, lots, partners, stock_write_off


@stock_group.command("write-off")
@click.option("--item", "sku", required=True, help="Item SKU.")
@click.option(
    "--quantity", "quantity_text", required=True, help="How much to take off, for example 2."
)
@click.option("--location", "location_code", required=True, help="Location the stock leaves.")
@click.option("--lot", "lot_code", default=None, help="Lot code, when the stock carries one.")
@click.option("--reason", "reason", required=True, help="Why the stock is gone, in words.")
@click.option("--customer", help="Owner of the stock when several customers share a lot.")
@click.pass_obj
def stock_write_off_command(
    app: AppContext,
    sku: str,
    customer: str | None,
    quantity_text: str,
    location_code: str,
    lot_code: str | None,
    reason: str,
) -> int:
    """Take stock off a location on purpose, recording why it went."""
    quantity = Quantity.parse(quantity_text)

    def resolve(tx: Transaction) -> tuple[str, str | None]:
        item = items.require_by_sku(tx, sku)
        lot_id = None if lot_code is None else lots.resolve(tx, lot_code).id
        return item.id, lot_id

    item_id, lot_id = app.read(resolve)
    gone = app.write(
        stock_write_off.write_off,
        item_id=item_id,
        owner_id=None if customer is None else app.read(partners.require_by_code, code=customer).id,
        sku=sku,
        quantity=quantity,
        location_code=location_code,
        reason=reason,
        lot_id=lot_id,
    )
    if app.json_output:
        emit_json(
            {
                "sku": gone.sku,
                "quantity": gone.quantity.format(),
                "location": gone.place,
                "reason": gone.reason,
            }
        )
        return 0
    emit_line(f"wrote off {gone.quantity.format()} {gone.sku} at {gone.place}: {gone.reason}")
    return 0
