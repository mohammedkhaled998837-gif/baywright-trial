"""What each shelf earned: the storage money charged against the place it was charged for.

A storage bill is one number for the whole period, and it hides the floor: a full aisle at a low
rate and a few pallets in a premium bay can bill the same. The charge already carries the
location it was priced on, and the location carries its kind and its capacity, so the money per
shelf and the money per unit-day are both on the record and nothing puts them together.

The yield is money per thousand unit-days rather than per shelf, because shelves are not the
same size: a location that earns more because it holds more is not a better location, and the
number that compares them is what a day of its space collected.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import billing, locations

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000
PER_YIELD: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class LocationYield:
    """One location's storage charges: how many, how many unit-days, and what they earned."""

    code: str
    kind: str
    charges: int
    quantity_days_milli: int
    amount: Money

    @property
    def quantity_days(self) -> str:
        """The unit-days priced here, in whole days with the milli part kept when there is one."""
        whole, remainder = divmod(self.quantity_days_milli, MILLI)
        return f"{whole}" if remainder == 0 else f"{whole}.{remainder:03d}".rstrip("0")

    @property
    def yield_per_thousand(self) -> Money:
        """What a thousand unit-days in this location earned."""
        if self.quantity_days_milli == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=PER_YIELD * MILLI,
            denominator=self.quantity_days_milli,
            rounding=Rounding.HALF_UP,
        )


def by_location(tx: Transaction) -> list[LocationYield]:
    """Every location with a storage charge, the one that earned most first."""
    codes = {place.id: place for place in locations.list_locations(tx, limit=MAX_ROWS)}
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        row = running.setdefault(charge.location_id, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_days_milli
        row[2] += charge.amount.cents
    found: list[LocationYield] = []
    for location_id, counts in running.items():
        place = codes.get(location_id)
        found.append(
            LocationYield(
                code=place.code if place is not None else location_id,
                kind=place.kind.value if place is not None else "unknown",
                charges=counts[0],
                quantity_days_milli=counts[1],
                amount=Money(counts[2]),
            )
        )
    return sorted(found, key=lambda row: (-row.amount.cents, row.code))
