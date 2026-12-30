"""
What the write-offs were for, added up.

One write-off is a decision about one pallet. Fifty of them in a month are a pattern, and
the pattern is what a manager can act on: damage at one location, expiry on one item,
samples for one salesperson. The log lists them one at a time and the totals are what make
the pattern visible.

Every reason is listed with how many write-offs carried it and how many units went, the
biggest first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import support, write_off_log

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReasonTotal:
    """One reason the stock went: how many write-offs and how many units."""

    reason: str
    write_offs: int
    quantity: Quantity


def by_reason(tx: Transaction) -> list[ReasonTotal]:
    """Every write-off reason with its totals, the most units first."""
    support.check_page_size(MAX_ROWS)
    units: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for entry in write_off_log.entries(tx):
        label = entry.reason or "no reason given"
        units[label] += entry.quantity.milli
        counts[label] += 1
    found = [
        ReasonTotal(reason=reason, write_offs=counts[reason], quantity=Quantity(milli))
        for reason, milli in units.items()
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.reason))
