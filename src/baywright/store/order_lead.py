"""How much notice each order gave between being placed and the day it was asked for.

A warehouse staffed for the average notice it gets is a warehouse that is short-staffed on the days
the notice is short. An order placed on Friday for Monday is a pick that has to happen before the
weekend; the same order placed a fortnight ahead is a pick that fits wherever the day has room. The
order carries both days, so the notice is arithmetic over rows already on the record.

An order with no day asked for has no notice to measure and is left out: it is not an order placed
too late, it is an order nobody has committed to a day for.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import orders

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000
SHORT_NOTICE_DAYS: Final[int] = 1


@dataclass(frozen=True, slots=True)
class NoticeBand:
    """One band of notice: how many orders gave it and what part of the work that is."""

    band: str
    orders: int


def bands(tx: Transaction) -> list[tuple[NoticeBand, int]]:
    """The orders counted by how much notice they gave, the shortest notice first."""
    running: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        if order.requested_at is None:
            continue
        days = (order.requested_at.date() - order.created_at.date()).days
        band = _band(days)
        running[band] = running.get(band, 0) + 1
    whole = sum(running.values())
    order_of = [
        "same day or less",
        "one day",
        "two to three days",
        "four to seven days",
        "a week or more",
    ]
    found = [NoticeBand(band=band, orders=count) for band, count in running.items()]
    ranked = sorted(found, key=lambda row: (order_of.index(row.band), row.band))
    return [(row, _share_of(row.orders, whole)) for row in ranked]


def short_notice(tx: Transaction) -> int:
    """How many orders were asked for within one day of being placed."""
    return sum(
        row.orders for row, _share in bands(tx) if row.band in {"same day or less", "one day"}
    )


def _band(days: int) -> str:
    """The band a notice of this many days falls in."""
    if days <= 0:
        return "same day or less"
    if days == 1:
        return "one day"
    if days <= 3:
        return "two to three days"
    if days <= 7:
        return "four to seven days"
    return "a week or more"


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
