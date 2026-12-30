"""
What part of a month's bill lines, and of its money, each source of charge is.

A bill is built from the shelf and from the work, and a charge-mix page says how the two divide
for a customer. It does not say how many lines each source needs: a month of storage charges is
one line per customer, and a month of handling charges is one line per document, so a month
whose money is mostly storage can still be a month of hundreds of handling lines. The bill lines
carry the source and the money, so the split is arithmetic over rows already on the record.

A voided bill contributes nothing, because its lines are not owed. The month is the month the
billed period ended in, which is when the work happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class SourceLines:
    """One source of charge in one month: how many lines and what money they carried."""

    month: str
    source: str
    lines: int
    amount: Money


def by_source(tx: Transaction) -> list[tuple[SourceLines, int]]:
    """Each month and source with its part of the money billed, oldest month first."""
    rows = tx.query_all(
        "SELECT i.period_end AS period_end, line.source AS source, COUNT(*) AS lines, "
        "SUM(line.amount_cents) AS cents FROM invoice_line line "
        "JOIN invoice i ON i.id = line.invoice_id "
        "WHERE i.voided_at IS NULL GROUP BY i.period_end, line.source",
    )
    by_month: dict[str, int] = {}
    found: list[SourceLines] = []
    for row in rows:
        end = date.fromisoformat(str(row["period_end"]))
        month = f"{end.year:04d}-{end.month:02d}"
        cents = int(row["cents"])
        by_month[month] = by_month.get(month, 0) + cents
        found.append(
            SourceLines(
                month=month,
                source=str(row["source"]),
                lines=int(row["lines"]),
                amount=Money(cents),
            )
        )
    ranked = sorted(found, key=lambda row: (row.month, -row.amount.cents, row.source))
    return [(row, _share_of(row.amount.cents, by_month[row.month])) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
