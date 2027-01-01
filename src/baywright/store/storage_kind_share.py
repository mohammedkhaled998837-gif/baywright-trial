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

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import billing, locations
from baywright.store.report_shares import money_share as _share_of


@dataclass(frozen=True, slots=True)
class KindMoney:
    """One kind of location, what it earned, and its part of the storage money."""

    kind: str
    charges: int
    amount: Money


def by_kind(tx: Transaction) -> list[tuple[KindMoney, int]]:
    """Each kind of location with its part of the storage money, the largest first."""
    kinds = {place.id: place.kind.value for place in locations.list_locations(tx)}
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx):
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
