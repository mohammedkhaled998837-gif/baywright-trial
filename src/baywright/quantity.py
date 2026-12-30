"""Quantities as exact integers.

A warehouse quantity is stored as an integer number of milli-units, so 1 each is
1000 and 2.5 kg is 2500. Floats never touch a quantity: a float would make two
receipts of 0.1 disagree with one receipt of 0.2, and the ledger has to add up.
Anything finer than a milli-unit is refused rather than rounded.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Final

from baywright.errors import InputError
from baywright.scaled import ExactScaled, Rounding

MILLI_PER_UNIT: Final[int] = 1000
MAX_MILLI: Final[int] = 10**15


class Quantity(ExactScaled):
    """An exact quantity in milli-units."""

    scale = MILLI_PER_UNIT
    limit = MAX_MILLI
    field_name = "quantity"

    @property
    def milli(self) -> int:
        """The quantity in whole milli-units."""
        return self.units


def parse_decimal(text: str, *, field: str) -> Decimal:
    """Parse a decimal string for arithmetic that is neither money nor a quantity."""
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise InputError("value is not a decimal number", field=field, value=str(text)) from exc
    if value.is_nan() or value.is_infinite():
        raise InputError("value is not a finite number", field=field, value=text)
    return value


__all__ = ["MILLI_PER_UNIT", "MAX_MILLI", "Quantity", "Rounding", "parse_decimal"]
