"""Summarise the delays and values of billing events by customer."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TypeVar

from baywright.money import Money

Row = TypeVar("Row")


@dataclass(slots=True)
class _Totals:
    count: int = 0
    days: int = 0
    worst: int = 0
    cents: int = 0

    @property
    def average(self) -> int:
        return self.days // self.count


def by_customer(
    events: Iterable[tuple[str, int, Money]],
    result: Callable[[str, int, int, int, Money], Row],
) -> list[Row]:
    """Group by customer and rank by whole days, the slowest average first."""
    running: dict[str, _Totals] = {}
    for customer, days, amount in events:
        totals = running.setdefault(customer, _Totals())
        totals.count += 1
        totals.days += days
        totals.worst = max(totals.worst, days)
        totals.cents += amount.cents
    ranked = sorted(running.items(), key=lambda pair: (-pair[1].average, pair[0]))
    return [
        result(customer, row.count, row.average, row.worst, Money(row.cents))
        for customer, row in ranked
    ]
