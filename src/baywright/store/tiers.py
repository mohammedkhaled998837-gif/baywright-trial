"""A storage tariff priced in blocks: the first so much costs one price, the rest another.

A customer contract rarely says "one price per unit per day". It says the first
hundred unit-days cost five cents and everything above that ten, so the price of a
period depends on where in the blocks the usage falls. Each block is priced on its
own and the last, open block takes whatever is left, which is the same arithmetic
as a flat tariff with one block.

The blocks are kept beside the dated tariff they belong to rather than inside it,
because a tariff is a price on a day and the blocks are a shape that price has.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import support, tariff

TIER_PREFIX: Final[str] = "srti"
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class RateTier:
    """One block of usage and the price that applies inside it."""

    id: str
    rate_id: str
    up_to_milli: int | None
    cents_per_unit_day: int


def require_tier(tx: Transaction, tier_id: str) -> RateTier:
    """The tier with this identifier, or a typed not-found error."""
    row = support.require_row(
        tx, table="storage_rate_tier", identifier=tier_id, entity="storage rate tier"
    )
    return _tier_of(row)


def _tier_of(row: sqlite3.Row) -> RateTier:
    return RateTier(
        id=str(row["id"]),
        rate_id=str(row["rate_id"]),
        up_to_milli=support.integer_or_none(row["up_to_milli"]),
        cents_per_unit_day=int(row["cents_per_unit_day"]),
    )


def tiers_of(tx: Transaction, rate_id: str) -> list[RateTier]:
    """The blocks of one tariff, smallest first."""
    rows = tx.query_all(
        "SELECT * FROM storage_rate_tier WHERE rate_id = ? "
        "ORDER BY up_to_milli IS NULL, up_to_milli",
        (rate_id,),
    )
    return [_tier_of(row) for row in rows]


def price_of(*, quantity_days_milli: int, cents_per_unit_day: int, tiers: list[RateTier]) -> Money:
    """What this much usage costs under a flat tariff or a tiered one.

    A tiered tariff prices each block separately: the usage inside a block pays
    that block's price, and the last block takes whatever is left. Without tiers
    the whole quantity pays the rate, which is the same arithmetic with one block.
    """
    if not tiers:
        return tariff.amount(cents_per_unit_day, quantity_milli=quantity_days_milli)
    remaining = quantity_days_milli
    lower = 0
    total = Money(0)
    for tier in tiers:
        if remaining <= 0:
            break
        ceiling = quantity_days_milli if tier.up_to_milli is None else tier.up_to_milli
        inside = min(remaining, max(0, ceiling - lower))
        if inside > 0:
            total = Money(
                total.cents + tariff.amount(tier.cents_per_unit_day, quantity_milli=inside).cents
            )
            remaining -= inside
        lower = ceiling
    return total
