"""Commands for what the warehouse holds and where it goes.

`bay stock on-hand` answers what is where, straight from the ledger. The putaway
commands answer where a quantity should go and then move it: `suggest` shows the
ranked locations without changing anything, `place` ranks the same way and
writes the transfer.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.options import ITEM_OPTION, LIMIT_OPTION, LOT_OPTION, QUANTITY_OPTION
from baywright.cli.render import (
    emit_csv,
    emit_json,
    emit_line,
    emit_outcome,
    emit_records,
    render_table,
)
from baywright.cli.render.inbound_records import (
    CANDIDATE_HEADERS,
    STOCK_HEADERS,
    candidate_dict,
    candidate_row,
    move_dict,
    stock_dict,
    stock_row,
)
from baywright.cli.render.labels import label_maps
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.store import item_ledger, partners, putaway, stock
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store

LEDGER_HEADERS = ("WHEN", "KIND", "LOCATION", "LOT", "QUANTITY", "ON HAND")


@click.group("stock")
def stock_group() -> None:
    """What the warehouse holds, summed from the ledger."""


@click.group("putaway")
def putaway_group() -> None:
    """Where received stock should go, and moving it there."""


def _lot_id(tx: Transaction, *, item_id: str, lot_code: str | None) -> str | None:
    """The identifier of the named lot, or ``None`` when no code was given."""
    if lot_code is None:
        return None
    return lot_store.require_by_item_and_code(tx, item_id=item_id, code=lot_code).id


@stock_group.command("ledger")
@click.option("--item", "item_sku", required=True, help="The SKU whose history to read.")
@click.option("--from", "since", default=None, help="First day to show, YYYY-MM-DD.")
@click.option("--to", "until", default=None, help="Day after the last to show, YYYY-MM-DD.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the moves as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_ledger(
    app: AppContext,
    item_sku: str,
    since: str | None,
    until: str | None,
    csv_target: str | None,
) -> int:
    """Show one item's moves in order, with the stock after each."""
    database = app.require_database()
    moves = item_ledger.ledger(
        database.read(),
        sku=item_sku,
        since=None if since is None else day_from_text(since, field="from"),
        until=None if until is None else day_from_text(until, field="to"),
    )
    if app.json_output:
        emit_json(
            {
                "sku": item_sku,
                "moves": [
                    {
                        "at": move.at.isoformat(),
                        "kind": move.kind,
                        "location": move.location,
                        "lot": move.lot,
                        "quantity": move.quantity.format(),
                        "balance_after": move.balance_after.format(),
                    }
                    for move in moves
                ],
                "count": len(moves),
                "on_hand": moves[-1].balance_after.format() if moves else "0",
            }
        )
        return 0
    rows = [
        [
            move.at.isoformat(),
            move.kind,
            move.location,
            move.lot,
            move.quantity.format(),
            move.balance_after.format(),
        ]
        for move in moves
    ]
    if csv_target is not None:
        return emit_csv(headers=LEDGER_HEADERS, rows=rows, target=csv_target, label="moves")
    if not moves:
        emit_line(f"{item_sku} has not moved")
        return 0
    emit_line(render_table(LEDGER_HEADERS, rows))
    emit_line(f"{item_sku}: {moves[-1].balance_after.format()} on hand after {len(moves)} moves")
    return 0


@stock_group.command("on-hand")
@click.option("--item", "item_sku", default=None, help="Only this SKU.")
@click.option("--location", "location_code", default=None, help="Only this location code.")
@click.option("--unplaced", is_flag=True, help="Only stock that is not in a location yet.")
@LIMIT_OPTION
@click.pass_obj
def stock_on_hand(
    app: AppContext,
    item_sku: str | None,
    location_code: str | None,
    unplaced: bool,
    limit: int,
) -> None:
    """Show what is on hand, by item, lot and location."""
    database = app.require_database()
    item_id = None if item_sku is None else item_store.require_by_sku(database.read(), item_sku).id
    location_id = (
        None
        if location_code is None
        else location_store.require_by_code(database.read(), location_code).id
    )
    found = stock.on_hand(
        database.read(),
        item_id=item_id,
        location_id=location_id,
        unplaced_only=unplaced,
        limit=limit,
    )
    skus = item_store.skus_by_id(database.read())
    codes, lots = label_maps(database.read())
    emit_records(
        app,
        found,
        key="stock",
        headers=STOCK_HEADERS,
        row=lambda entry: stock_row(
            entry,
            item_label=skus.get(entry.item_id),
            lot_label=lots.get(entry.lot_id or ""),
            location_label=codes.get(entry.location_id or ""),
        ),
        as_dict=stock_dict,
        empty="nothing on hand",
    )


@putaway_group.command("suggest")
@ITEM_OPTION
@QUANTITY_OPTION
@LOT_OPTION
@click.pass_obj
def putaway_suggest(app: AppContext, item_sku: str, quantity: str, lot_code: str | None) -> None:
    """Show the locations that can take this quantity, best first."""
    database = app.require_database()
    item = app.read(item_store.require_by_sku, sku=item_sku)
    ranked = putaway.candidates(
        database.read(),
        item_id=item.id,
        quantity=Quantity.parse(quantity),
        lot_id=_lot_id(database.read(), item_id=item.id, lot_code=lot_code),
    )
    emit_records(
        app,
        ranked,
        key="candidates",
        headers=CANDIDATE_HEADERS,
        row=candidate_row,
        as_dict=candidate_dict,
        empty="no location can take it",
    )


def _place(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_sku: str,
    quantity_milli: int,
    lot_code: str | None,
    location_code: str | None,
    customer: str | None,
) -> tuple[stock.StockMove, str, str]:
    """Move unplaced stock into a location and name where it went."""
    item = item_store.require_by_sku(tx, item_sku)
    lot_id = _lot_id(tx, item_id=item.id, lot_code=lot_code)
    target_id = None
    if location_code is not None:
        target_id = location_store.require_by_code(tx, location_code).id
    move = putaway.place(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        item_id=item.id,
        quantity=Quantity(quantity_milli),
        lot_id=lot_id,
        location_id=target_id,
        owner_id=None if customer is None else partners.require_by_code(tx, customer).id,
    )
    placed_at = location_store.require(tx, str(move.location_id))
    return move, item.sku, placed_at.code


@putaway_group.command("place")
@ITEM_OPTION
@QUANTITY_OPTION
@LOT_OPTION
@click.option(
    "--location", "location_code", default=None, help="Place here instead of the best fit."
)
@click.option("--customer", help="Owner when multiple customers have this stock on the dock.")
@click.pass_obj
def putaway_place(
    app: AppContext,
    item_sku: str,
    quantity: str,
    lot_code: str | None,
    location_code: str | None,
    customer: str | None,
) -> None:
    """Move unplaced stock into a location."""
    move, sku, code = app.write(
        _place,
        item_sku=item_sku,
        quantity_milli=Quantity.parse(quantity).milli,
        lot_code=lot_code,
        location_code=location_code,
        customer=customer,
    )
    emit_outcome(
        app, move, message=f"put away {move.quantity.format()} {sku} at {code}", as_dict=move_dict
    )
