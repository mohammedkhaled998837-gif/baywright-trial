"""
Which items keep being written off.

An item written off once is a pallet that was dropped. An item written off every month is a
product the warehouse cannot hold: it expires before it sells, it is too fragile for the
handling class it carries, or it is bought in quantities nobody orders. The write-off log
says what happened to one pallet; the totals say which item is the problem.

Every item with write-offs against it is listed, with how many and how many units, the most
units first.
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
class WriteOffItem:
    """One item with write-offs against it: the SKU, how many and how many units."""

    sku: str
    write_offs: int
    quantity: Quantity


def by_item(tx: Transaction) -> list[WriteOffItem]:
    """Every item stock was written off for, the most units first."""
    support.check_page_size(MAX_ROWS)
    units: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for entry in write_off_log.entries(tx):
        units[entry.sku] += entry.quantity.milli
        counts[entry.sku] += 1
    found = [
        WriteOffItem(sku=sku, write_offs=counts[sku], quantity=Quantity(milli))
        for sku, milli in units.items()
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
