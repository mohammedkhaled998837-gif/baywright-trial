"""How many stock movements each month wrote, and which kind they were.

A movement page says where stock went; it does not say how much the warehouse was handled in a
month. A month of receipts and putaway is a month of trucks and floor space, and a month of picks
and shipments is a month of aisles; both write the same ledger rows and only the kind tells them
apart. The movements carry the day and the kind, so the split is arithmetic over rows already on the
record.

The month is the month the movement happened, which is when the stock moved. Nothing is excluded:
a reversal is a movement the warehouse really did.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import support, warehouse

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class MoveMonth:
    """One kind of movement in one month: how many rows it wrote."""

    month: str
    kind: str
    moves: int


def by_kind(tx: Transaction) -> list[tuple[MoveMonth, int]]:
    """Each month and kind with its part of the movements, oldest month first."""
    support.check_page_size(MAX_ROWS)
    rows = tx.query_all(
        "SELECT substr(date(occurred_at, ?), 1, 7) AS month, kind, COUNT(*) AS moves "
        "FROM stock_move GROUP BY month, kind ORDER BY month, moves DESC, kind LIMIT ?",
        (f"{warehouse.offset_hours(tx):+d} hours", MAX_ROWS),
    )
    by_month: dict[str, int] = {}
    found: list[MoveMonth] = []
    for row in rows:
        month = str(row["month"])
        moves = int(row["moves"])
        by_month[month] = by_month.get(month, 0) + moves
        found.append(MoveMonth(month=month, kind=str(row["kind"]), moves=moves))
    return [(row, _share_of(row.moves, by_month[row.month])) for row in found]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
