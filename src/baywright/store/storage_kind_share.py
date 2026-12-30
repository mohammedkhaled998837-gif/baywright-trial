"""How the storage money divides between the kinds of place it is stored in.

Rent is charged per location kind, and a total says nothing about which kind of space the customer
is really paying for. A book that is mostly pick-face rent is a book of fast-moving stock that has
to be reachable; a book that is mostly bulk rent is a book of pallets in a shed, which is cheaper to
run and easier to lose to a competitor. The charges carry the location, the location carries its
kind, and nothing adds the money up by kind.

The share is of the storage money only, because handling is a different business and mixing it in
would make the split move whenever a delivery arrived.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import billing, locations

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class KindMoney:
    """One kind of location, what it earned, and its part of the storage money."""

    kind: str
    charges: int
    amount: Money


def by_kind(tx: Transaction) -> list[tuple[KindMoney, int]]:
    """Each kind of location with its part of the storage money, the largest first."""
    kinds = {place.id: place.kind.value for place in locations.list_locations(tx, limit=MAX_ROWS)}
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        kind = kinds.get(charge.location_id, "unknown")
        row = running.setdefault(kind, [0, 0])
        row[0] += 1
        row[1] += charge.amount.cents
    whole = sum_money([Money(counts[1]) for counts in running.values()])
    found = [
        KindMoney(kind=kind, charges=counts[0], amount=Money(counts[1]))
        for kind, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.amount.cents, row.kind))
    return [(row, _share_of(row.amount, whole)) for row in ranked]


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
