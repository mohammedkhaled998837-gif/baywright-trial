"""
Customers held with no day to look at the hold again.

A credit hold is a decision somebody made on a day, and the review date is what stops it being
a decision nobody revisits. A hold with no date outlives the problem it was made for: the
customer stops being able to order, nobody is reminded, and the reason on the record grows
older than the debt it was about. Nothing in the book brings it back.

Every customer on hold with no review date is listed, the longest held first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class HoldWithoutReview:
    """One held customer with no review day: its code, name, reason and when it was held."""

    code: str
    name: str
    reason: str
    held_at: str


def holds_without_review(tx: Transaction) -> list[HoldWithoutReview]:
    """Every customer on hold with no review date, the longest held first."""
    support.check_page_size(MAX_ROWS)
    found = [
        HoldWithoutReview(
            code=partner.code,
            name=partner.name,
            reason=partner.credit_hold_reason or "",
            held_at=partner.credit_hold_at.isoformat() if partner.credit_hold_at else "",
        )
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.credit_hold_at is not None and partner.credit_hold_review_on is None
    ]
    return sorted(found, key=lambda row: (row.held_at, row.code))
