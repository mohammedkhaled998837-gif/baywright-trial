"""Orders that are late: asked for a day that has passed and still not out of the door.

A warehouse is judged on the promise it made, and the promise is the day the customer
asked for. An order that is open past that day is not a backlog statistic - it is a
phone call waiting to happen - so this report names them: the order, the customer, the
day it was wanted, how late it is, and how much of it is still inside the building.

Shipped orders are not late and closed orders are not late, whatever their date: the
report is about what can still be acted on today. The short quantity is read from the
move ledger, so a part-shipped order shows the part that is left rather than the whole
order again.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, OrderStatus
from baywright.store import warehouse
from baywright.store.history import historical

SHIPMENT_REFERENCE = "outbound_order"

LATE_SQL = """
SELECT o.number AS number,
       partner.code AS customer,
       o.requested_at AS requested_at,
       COALESCE((SELECT SUM(line.quantity_milli) FROM order_line line
                 WHERE line.order_id = o.id), 0) AS ordered_milli,
       COALESCE((SELECT -SUM(move.quantity_milli) FROM stock_move move
                 WHERE move.kind = ? AND move.reference_type = ?
                 AND move.reference_id = o.id), 0) AS shipped_milli
FROM outbound_order o
JOIN partner ON partner.id = o.customer_id
WHERE o.status IN (?, ?) AND o.requested_at IS NOT NULL AND o.requested_at < ?
ORDER BY o.requested_at, o.number
"""

# A draft is still a promise: the day was asked for before the lines were finished, and
# an order that never left draft is the most late of all. A picked or shipped order is
# not late - it is on its way - and a cancelled one was never going to be.
STILL_WAITING: Final[tuple[OrderStatus, ...]] = (OrderStatus.DRAFT, OrderStatus.OPEN)


@dataclass(frozen=True, slots=True)
class LateOrder:
    """One order past the day it was wanted, and how much of it is still here."""

    number: str
    customer: str
    requested_on: date
    days_late: int
    ordered: Quantity
    shipped: Quantity
    short: Quantity


@historical
def late(tx: Transaction, *, as_of: date) -> list[LateOrder]:
    """Every open order whose requested day has passed, latest promise first."""
    rows = tx.query_all(
        LATE_SQL,
        (
            MoveKind.SHIPMENT.value,
            SHIPMENT_REFERENCE,
            STILL_WAITING[0].value,
            STILL_WAITING[1].value,
            as_of.isoformat(),
        ),
    )
    offset = warehouse.offset_hours(tx)
    found: list[LateOrder] = []
    for row in rows:
        requested_on = day_of(from_text(str(row["requested_at"])), offset_hours=offset)
        ordered = int(row["ordered_milli"])
        shipped = int(row["shipped_milli"])
        found.append(
            LateOrder(
                number=str(row["number"]),
                customer=str(row["customer"]),
                requested_on=requested_on,
                days_late=max(0, (as_of - requested_on).days),
                ordered=Quantity(ordered),
                shipped=Quantity(shipped),
                short=Quantity(max(0, ordered - shipped)),
            )
        )
    return found
