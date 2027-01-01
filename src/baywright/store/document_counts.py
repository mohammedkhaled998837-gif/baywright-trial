"""Monthly counts of lines or distinct items per warehouse document."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable
from typing import TypeVar

Row = TypeVar("Row")


def average(total: int, documents: int) -> int:
    if not documents:
        return 0
    whole, remainder = divmod(total, documents)
    return whole + 1 if remainder * 2 >= documents else whole


def monthly(
    rows: Iterable[sqlite3.Row], column: str, result: Callable[[str, int, int], Row]
) -> list[Row]:
    """Count every document, including those whose selected count is zero."""
    running: dict[str, tuple[int, int]] = {}
    for row in rows:
        month = str(row["created_at"])[:7]
        documents, total = running.get(month, (0, 0))
        running[month] = documents + 1, total + int(row[column])
    return [result(month, *running[month]) for month in sorted(running)]
