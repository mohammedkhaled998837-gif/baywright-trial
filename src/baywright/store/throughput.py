"""What the warehouse did each day: moves in, moves out, and the corrections between.

A manager asking "was last week busy" is not asking for a stock level - a level is a
photograph and says nothing about the work. This report counts the ledger instead: every
day in a window, how many moves were posted and how many units came in, went out and
were corrected, read straight from ``stock_move``, which is the only place a quantity is
allowed to live.

Days with no moves are not invented and days with moves are never merged: a quiet
Tuesday is absent rather than a zero, so the row a person sees is a day that happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_start, to_text
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind
from baywright.store import warehouse

DAILY_SQL: Final[str] = """
SELECT date(move.occurred_at, ?) AS day,
       COUNT(*) AS moves,
       COALESCE(SUM(CASE WHEN move.kind = ? THEN move.quantity_milli ELSE 0 END), 0) AS received,
       COALESCE(SUM(CASE WHEN move.kind = ? THEN -move.quantity_milli ELSE 0 END), 0) AS shipped,
       COALESCE(SUM(CASE WHEN move.kind IN (?, ?) THEN move.quantity_milli ELSE 0 END), 0)
         AS corrected
FROM stock_move move
WHERE move.occurred_at >= ? AND move.occurred_at < ?
GROUP BY day
ORDER BY day
"""


@dataclass(frozen=True, slots=True)
class DayThroughput:
    """One day of work: how many moves, and how much stock they moved."""

    day: date
    moves: int
    received: Quantity
    shipped: Quantity
    corrected: Quantity


def daily(tx: Transaction, *, period_start: date, period_end: date) -> list[DayThroughput]:
    """Every day with a move in the window, oldest first.

    The window is half-open on the end day, so two reports for consecutive periods
    never count the same move twice and never leave a day out between them.
    """
    if period_end < period_start:
        raise ValueError("the period has to end on or after it starts")
    offset = warehouse.offset_hours(tx)
    modifier = f"{offset:+d} hours"
    start = day_start(period_start, offset_hours=offset)
    end = day_start(period_end, offset_hours=offset)
    rows = tx.query_all(
        DAILY_SQL,
        (
            modifier,
            MoveKind.RECEIPT.value,
            MoveKind.SHIPMENT.value,
            MoveKind.ADJUSTMENT.value,
            MoveKind.COUNT_CORRECTION.value,
            to_text(start),
            to_text(end),
        ),
    )
    return [
        DayThroughput(
            day=date.fromisoformat(str(row["day"])),
            moves=int(row["moves"]),
            received=Quantity(int(row["received"])),
            shipped=Quantity(int(row["shipped"])),
            corrected=Quantity(int(row["corrected"])),
        )
        for row in rows
    ]
