"""The shape of a storage tariff.

A rate says what the warehouse charges to hold one unit of stock in a location of
one kind for one day, in cents, from a date. Rates are dated rather than edited:
a charge already issued has to keep the number it was issued with, so a new price
is a new row and the old one stays readable.
"""

from __future__ import annotations

from datetime import date
from typing import Final

from pydantic import Field

from baywright.spec.base import SpecModel
from baywright.spec.enums import LocationKind, RecordStatus

MAX_CENTS_PER_UNIT_DAY: Final[int] = 10**9


class StorageRateSpec(SpecModel):
    """A validated storage tariff."""

    location_kind: LocationKind
    cents_per_unit_day: int = Field(ge=0, le=MAX_CENTS_PER_UNIT_DAY)
    currency: str = Field(min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    effective_from: date
    status: RecordStatus = RecordStatus.ACTIVE
