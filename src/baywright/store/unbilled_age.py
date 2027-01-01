"""How long the priced work has been waiting for a bill.

The unbilled page says what is missing; it does not say whether the gap opened last week or
last quarter. The difference decides what to do about it: a charge from a period that ended
days ago is a bill still to be written, while one from three months ago is money the
warehouse has already spent and will not collect without an argument.

So this ages each unbilled charge from the day its period ended - the day the work was
finished and the money became owed - and gathers them into bands. The bands are fixed
rather than fitted to the data, because a page whose buckets move is a page two people
cannot compare.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import unbilled
from baywright.store.history import historical

BANDS: Final[tuple[tuple[str, int, int | None], ...]] = (
    ("0-30", 0, 30),
    ("31-60", 31, 60),
    ("61-90", 61, 90),
    ("over 90", 91, None),
)


@dataclass(frozen=True, slots=True)
class AgedCharge:
    """One unbilled charge and the days since its period ended."""

    kind: str
    charge_id: str
    period_end: date
    days: int
    amount: Money


@dataclass(frozen=True, slots=True)
class AgeBand:
    """One band of waiting, with what is sitting in it."""

    label: str
    charges: int
    amount: Money


def _band_of(days: int) -> str:
    """Which fixed band a waiting charge falls in."""
    for label, low, high in BANDS:
        if days >= low and (high is None or days <= high):
            return label
    return BANDS[0][0]


@historical
def aged(tx: Transaction, *, as_of: date) -> list[AgedCharge]:
    """Every unbilled charge with its age, the oldest first."""
    found = [
        AgedCharge(
            kind=charge.kind,
            charge_id=charge.charge_id,
            period_end=charge.period_end,
            days=max(0, (as_of - charge.period_end).days),
            amount=charge.amount,
        )
        for charge in unbilled.charges(tx)
    ]
    return sorted(found, key=lambda row: (-row.days, row.kind, row.charge_id))


@historical
def bands(tx: Transaction, *, as_of: date) -> list[AgeBand]:
    """The same charges gathered into the fixed bands, the oldest band first."""
    running: dict[str, list[int]] = {}
    for charge in aged(tx, as_of=as_of):
        row = running.setdefault(_band_of(charge.days), [0, 0])
        row[0] += 1
        row[1] += charge.amount.cents
    return [
        AgeBand(label=label, charges=counts[0], amount=Money(counts[1]))
        for label, _low, _high in BANDS
        if (counts := running.get(label)) is not None
    ]


@historical
def total(tx: Transaction, *, as_of: date) -> Money:
    """What every unbilled charge comes to, however long it has waited."""
    return sum_money([charge.amount for charge in aged(tx, as_of=as_of)])
