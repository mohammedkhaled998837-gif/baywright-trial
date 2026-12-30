"""
One lot code used for more than one item.

A lot code is how a delivery is named after it has left the dock: the supplier's recall says
a code, and the book is asked what is under it. When the same code covers two items, the
answer is two answers, and a recall has to pull both or guess which one is meant. The code
is only unique per item in the book, which is why this happens without anything being wrong
at the door.

Every lot code that two or more items answer to is listed, with the SKUs that share it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SharedLotCode:
    """One lot code two items answer to: the code and the SKUs that share it."""

    code: str
    skus: tuple[str, ...]


def colliding_codes(tx: Transaction) -> list[SharedLotCode]:
    """Every lot code two or more items answer to, by code."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    per_code: dict[str, set[str]] = defaultdict(set)
    for row in tx.query_all("SELECT code, item_id FROM lot"):
        per_code[str(row["code"])].add(str(row["item_id"]))
    found = [
        SharedLotCode(
            code=code,
            skus=tuple(sorted(skus.get(item_id, item_id) for item_id in item_ids)),
        )
        for code, item_ids in per_code.items()
        if len(item_ids) > 1
    ]
    return sorted(found, key=lambda row: row.code)
