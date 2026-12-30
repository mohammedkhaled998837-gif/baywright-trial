"""The invoice numbers that are missing from the run.

A bill is a numbered document, and a gap in the numbers is the one thing an auditor looks for
first: a number that was used and destroyed, or one that was never used at all. Both happen -
a voided bill keeps its number, a run that crashed halfway leaves a hole - and the difference
matters, so this lists the holes and lets the person holding the book explain them.

Only numbers that end in a whole number are checked, and only inside the span the warehouse
actually used. A numbering scheme that starts at a different place each year is not a gap, and
neither is the space between one prefix and another: what this reads is one run, from its
lowest number to its highest, and every whole number in between that no invoice carries.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_INVOICES: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NumberRun:
    """One prefix's run of numbers: how far it reached and which ones are missing."""

    prefix: str
    first: int
    last: int
    issued: int
    missing: list[int]

    @property
    def complete(self) -> bool:
        """Whether every number between the first and the last was used."""
        return not self.missing


def _split(number: str) -> tuple[str, int] | None:
    """The prefix and the whole number a code ends with, or nothing when it has none."""
    head, _, tail = number.rpartition("-")
    if not head or not tail.isdigit():
        return None
    return head, int(tail)


def runs(tx: Transaction) -> list[NumberRun]:
    """Every numbering run on the books, the ones with holes first."""
    return runs_from(invoice.number for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES))


def runs_from(numbers: Iterable[str]) -> list[NumberRun]:
    """The runs a set of invoice numbers describes, without reading the database.

    Kept separate from :func:`runs` so the rule can be exercised on its own: the shape of a
    numbering run is arithmetic, and a test that has to issue two bills to check a gap is
    testing the invoicing rules as much as this one.
    """
    seen: dict[str, list[int]] = {}
    for number in numbers:
        split = _split(number)
        if split is None:
            continue
        prefix, value = split
        seen.setdefault(prefix, []).append(value)
    found: list[NumberRun] = []
    for prefix, values in seen.items():
        low, high = min(values), max(values)
        used = set(values)
        missing = [value for value in range(low, high + 1) if value not in used]
        found.append(
            NumberRun(
                prefix=prefix,
                first=low,
                last=high,
                issued=len(values),
                missing=missing,
            )
        )
    return sorted(found, key=lambda run: (run.complete, run.prefix))
