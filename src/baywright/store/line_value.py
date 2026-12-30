"""
What an average bill line is worth, by source and by month.

A line count says how much paperwork a month was; it does not say what a line carried. Forty
handling lines at a pound each and one storage line at forty pounds are the same money and a
very different month, and the average line is the number that shows which one it was. The bill
lines carry the source and the money, so the average is arithmetic over rows already on the
record.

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


@dataclass(frozen=True, slots=True)
class SourceValue:
    """One source of charge in one month: how many lines and what an average one was worth."""

    month: str
    source: str
    lines: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one line of that source was worth on average."""
        if self.lines == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.lines, rounding=Rounding.HALF_UP
        )


def by_source(tx: Transaction) -> list[SourceValue]:
    """Each month and source, oldest month first, the one carrying most money first."""
    rows = tx.query_all(
        "SELECT i.period_end AS period_end, line.source AS source, COUNT(*) AS lines, "
        "SUM(line.amount_cents) AS cents FROM invoice_line line "
        "JOIN invoice i ON i.id = line.invoice_id "
        "WHERE i.voided_at IS NULL GROUP BY i.period_end, line.source",
    )
    found: list[SourceValue] = []
    for row in rows:
        end = date.fromisoformat(str(row["period_end"]))
        found.append(
            SourceValue(
                month=f"{end.year:04d}-{end.month:02d}",
                source=str(row["source"]),
                lines=int(row["lines"]),
                amount=Money(int(row["cents"])),
            )
        )
    return sorted(found, key=lambda row: (row.month, -row.amount.cents, row.source))
