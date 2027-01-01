"""Elapsed time between two events, with unfinished documents counted separately."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Generic, Protocol, TypeVar

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import support


def minutes_between(start: datetime, end: datetime | None) -> int | None:
    if end is None:
        return None
    return max(int((end - start).total_seconds() // 60), 0)


class Wait(Protocol):
    @property
    def number(self) -> str: ...

    @property
    def minutes(self) -> int | None: ...


Row = TypeVar("Row", bound=Wait)


@dataclass(frozen=True, slots=True)
class Lag(Generic[Row]):
    rows: list[Row]

    @property
    def waiting(self) -> int:
        return sum(row.minutes is None for row in self.rows)

    @property
    def longest(self) -> int:
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        done = [minutes for row in self.rows if (minutes := row.minutes) is not None]
        return sum(done) // len(done) if done else 0


def wait_order(row: Wait) -> tuple[int, str]:
    minutes = row.minutes
    return -(minutes if minutes is not None else 10**9), row.number


@dataclass(frozen=True, slots=True)
class PostingWait:
    number: str
    opened_at: datetime
    posted_at: datetime | None

    @property
    def minutes(self) -> int | None:
        return minutes_between(self.opened_at, self.posted_at)


_STAMPS = (
    "SELECT o.number AS number,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = ?) AS started,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = ?) AS finished"
    " FROM outbound_order o ORDER BY o.number LIMIT ?"
)


def order_waits(
    tx: Transaction,
    start: str,
    end: str,
    row_type: Callable[[str, datetime, datetime | None], Row],
    *,
    limit: int | None,
) -> list[Row]:
    """Page by order number before dropping orders that never reached the first event."""
    support.check_page_size(limit)
    rows = []
    for row in tx.query_page(_STAMPS, (start, end), limit=limit):
        if row["started"] is None:
            continue
        finished = row["finished"]
        rows.append(
            row_type(
                str(row["number"]),
                from_text(row["started"]),
                None if finished is None else from_text(finished),
            )
        )
    return sorted(rows, key=wait_order)
