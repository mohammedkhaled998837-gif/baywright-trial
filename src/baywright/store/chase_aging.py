"""
How long stock has been waiting for a shelf, in bands.

An average wait hides the pallet that has been standing there a fortnight: the mean of one
forgotten receipt and nine put away the same hour is a number nobody acts on. The bands say
how much of the waiting is a morning's work and how much of it is a decision somebody has
not made.

The bands are counted from the day the receipt was posted, and the oldest band is open-
ended: a receipt waiting a month is not a different kind of problem from one waiting three
weeks, it is the same problem with a worse number.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import putaway_worklist
from baywright.store.history import historical

BANDS: Final[tuple[tuple[str, int, int | None], ...]] = (
    ("same day", 0, 0),
    ("2-7 days", 2, 7),
    ("8-30 days", 8, 30),
    ("over 30 days", 31, None),
)


@dataclass(frozen=True, slots=True)
class Band:
    """One age band: how many receipt lines wait in it and how much stock."""

    label: str
    lines: int
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class AgingReport:
    """The waiting split into bands, oldest first."""

    as_of: date
    bands: list[Band]

    @property
    def lines(self) -> int:
        """How many lines are waiting in total."""
        return sum(band.lines for band in self.bands)

    @property
    def quantity(self) -> Quantity:
        """How much stock is waiting in total."""
        total = Quantity.zero()
        for band in self.bands:
            total = total + band.quantity
        return total

    @property
    def worst(self) -> str | None:
        """The oldest band that still holds something, or nothing when none does."""
        return next((band.label for band in reversed(self.bands) if band.lines), None)


def _band_for(age_days: int) -> str:
    """Which band an age in days falls in: the last band is open-ended, so one always matches."""
    return next(
        label
        for label, low, high in BANDS
        if age_days >= low and (high is None or age_days <= high)
    )


@historical
def report(tx: Transaction, *, as_of: date, limit: int | None = None) -> AgingReport:
    """Read the waiting stock and put each line in an age band."""
    waiting = putaway_worklist.worklist(tx, as_of=as_of, limit=limit)
    counted: dict[str, tuple[int, int]] = {label: (0, 0) for label, _, _ in BANDS}
    for line in waiting.lines:
        label = _band_for(line.age_days)
        lines, total = counted[label]
        counted[label] = (lines + 1, total + line.outstanding.milli)
    return AgingReport(
        as_of=as_of,
        bands=[
            Band(label=label, lines=counted[label][0], quantity=Quantity(counted[label][1]))
            for label, _, _ in BANDS
        ],
    )
