"""Which items the storage money actually comes from.

A storage bill is one number per period and the customer sees a total; inside it, one slow-moving
pallet of a bulky item can be earning more than a shelf of fast movers, because storage is charged
by the day the stock sits. The charge carries the item it priced, and the item carries its SKU, so
the money per item is on the record and nothing adds it up.

The yield is money per thousand unit-days, so a cheap item held for months and a dear one held for
days land on one scale: the first is what a warehouse is for, and the second is a customer using
the floor as a corridor.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import billing, items

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000
PER_YIELD: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class ItemYield:
    """One item's storage charges: how many, how many unit-days, and what they earned."""

    sku: str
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
        """What a thousand unit-days of this item earned."""
        if self.quantity_days_milli == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=PER_YIELD * MILLI,
            denominator=self.quantity_days_milli,
            rounding=Rounding.HALF_UP,
        )


def by_item(tx: Transaction) -> list[ItemYield]:
    """Every item with a storage charge, the one that earned most first."""
    skus = {item.id: item.sku for item in items.list_items(tx, limit=MAX_ROWS)}
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        row = running.setdefault(charge.item_id, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_days_milli
        row[2] += charge.amount.cents
    found = [
        ItemYield(
            sku=skus.get(item_id, item_id),
            charges=counts[0],
            quantity_days_milli=counts[1],
            amount=Money(counts[2]),
        )
        for item_id, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.sku))
