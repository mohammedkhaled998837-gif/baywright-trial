"""One item's whole history, in order, with the stock after every move.

"Where did these three units go" is answered by the ledger and by nothing else: a stock
level is a number with no story behind it, and a customer or an auditor asking why the
count is what it is needs the moves. This reads ``stock_move`` for one item and carries a
running balance, so the last line is the quantity the warehouse holds.

The balance is the sum of every move for the item, which is the same sum the stock
report makes: one item, one ledger, one answer. Moves are never edited, so the history
here is the history - a correction appears as its own row, on its own day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.quantity import Quantity
from baywright.store import support, warehouse

ITEM_SQL = """
SELECT move.occurred_at AS occurred_at,
       move.kind AS kind,
       move.quantity_milli AS quantity_milli,
       move.reference_type AS reference_type,
       move.reference_id AS reference_id,
       COALESCE(location.code, '') AS location,
       COALESCE(lot.code, '') AS lot
FROM stock_move move
JOIN item ON item.id = move.item_id
LEFT JOIN location ON location.id = move.location_id
LEFT JOIN lot ON lot.id = move.lot_id
WHERE item.sku = ?
ORDER BY move.occurred_at, move.id
"""


@dataclass(frozen=True, slots=True)
class ItemMove:
    """One move of one item, and what the item's stock was after it."""

    at: datetime
    kind: str
    location: str
    lot: str
    quantity: Quantity
    balance_after: Quantity


def ledger(
    tx: Transaction, *, sku: str, since: date | None = None, until: date | None = None
) -> list[ItemMove]:
    """Every move for one item, oldest first, with a running stock.

    A window narrows what is shown but not what is carried: the balance after a move is
    the item's stock at that moment, so a ledger that starts mid-history still starts
    from the real figure rather than from zero.
    """
    row = support.fetch_by_column(tx, table="item", column="sku", value=sku)
    if row is None:
        raise ConflictError("no item has that sku", sku=sku)
    offset = warehouse.offset_hours(tx)
    running = 0
    found: list[ItemMove] = []
    for move in tx.query_all(ITEM_SQL, (sku,)):
        moment = from_text(str(move["occurred_at"]))
        quantity = int(move["quantity_milli"])
        running += quantity
        moved_on = day_of(moment, offset_hours=offset)
        if since is not None and moved_on < since:
            continue
        if until is not None and moved_on >= until:
            continue
        found.append(
            ItemMove(
                at=moment,
                kind=str(move["kind"]),
                location=str(move["location"]),
                lot=str(move["lot"]),
                quantity=Quantity(quantity),
                balance_after=Quantity(running),
            )
        )
    return found
