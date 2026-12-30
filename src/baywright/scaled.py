"""Exact scaled integers: the arithmetic shared by money and quantities.

Both value objects in Baywright are the same thing wearing different clothes: an
integer count of the smallest unit (a cent, a milli-unit), a fixed number of
decimals for display, and a refusal to accept anything finer than that unit. This
module holds that arithmetic once, so a rounding rule or a split remainder is
fixed in one place rather than in each type that needs it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_UP, Decimal
from enum import Enum
from typing import ClassVar, Final, TypeVar

from baywright.errors import InputError

MAX_SCALED: Final[int] = 10**15
_PLAIN_DECIMAL = re.compile(r"^(?P<sign>[+-]?)(?P<whole>\d{1,15})(?:\.(?P<fraction>\d+))?$")

Scaled = TypeVar("Scaled", bound="ExactScaled")


class Rounding(str, Enum):
    """The rounding rule applied when a calculation cannot land on a whole unit."""

    HALF_UP = "half_up"
    HALF_EVEN = "half_even"
    DOWN = "down"
    UP = "up"


_DECIMAL_ROUNDING = {
    Rounding.HALF_UP: ROUND_HALF_UP,
    Rounding.HALF_EVEN: ROUND_HALF_EVEN,
    Rounding.DOWN: ROUND_DOWN,
    Rounding.UP: ROUND_UP,
}


def decimals_for(scale: int) -> int:
    """How many decimal places a scale of 10, 100 or 1000 displays."""
    if scale < 10:
        raise InputError("scale must be at least ten", field="scale", value=scale)
    return len(str(scale)) - 1


def parse_scaled(text: str, *, scale: int, field: str) -> int:
    """Parse a plain decimal string into an integer scaled by ``scale``.

    The grammar is deliberately narrow: no thousands separators, no exponent, no
    whitespace beyond the ends, and no more decimals than the scale allows. A
    value outside the grammar is a user error, never something to coerce.
    """
    if not isinstance(text, str):
        raise InputError("value must be text", field=field, received=type(text).__name__)
    match = _PLAIN_DECIMAL.match(text.strip())
    if match is None:
        raise InputError("value is not a plain decimal number", field=field, value=text)
    allowed = decimals_for(scale)
    fraction = match.group("fraction") or ""
    if len(fraction) > allowed:
        raise InputError(f"value has more than {allowed} decimal places", field=field, value=text)
    scaled = int(match.group("whole")) * scale
    if fraction:
        scaled += int(fraction.ljust(allowed, "0"))
    if match.group("sign") == "-":
        scaled = -scaled
    return scaled


def check_scaled_int(value: object, *, limit: int, field: str) -> int:
    """Accept an exact integer in range, refusing a float, a bool or an overflow."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError(f"{field} must be a whole number", field=field)
    if abs(value) > limit:
        raise InputError(f"{field} is out of range", field=field, value=value)
    return value


def whole_units(amount: Decimal, *, scale: int, rounding: Rounding | None, field: str) -> int:
    """Convert a Decimal in display units to scaled integers, under a stated rule.

    Without a rule, a value that needs a fraction of the smallest unit is refused:
    a silently rounded cent or milli-unit is how a ledger stops adding up.
    """
    if amount.is_nan() or amount.is_infinite():
        raise InputError("value is not a finite number", field=field)
    scaled = amount * scale
    if rounding is None:
        if scaled != scaled.to_integral_value():
            raise InputError(
                f"{field} would need a fraction of its smallest unit; name a rounding rule",
                field=field,
                value=str(amount),
            )
        return int(scaled)
    return int(scaled.quantize(Decimal(1), rounding=_DECIMAL_ROUNDING[rounding]))


def format_scaled(units: int, *, scale: int) -> str:
    """Render scaled integers with the fewest digits that stay exact."""
    sign = "-" if units < 0 else ""
    whole, remainder = divmod(abs(units), scale)
    if remainder == 0:
        return f"{sign}{whole}"
    fraction = str(remainder).rjust(decimals_for(scale), "0").rstrip("0")
    return f"{sign}{whole}.{fraction}"


def split_proportional(total: int, weights: Sequence[int], *, field: str) -> tuple[int, ...]:
    """Split ``total`` in proportion to ``weights`` without losing a single unit.

    The remainder goes to the largest fractional parts, ties to the earliest
    weight, so the same input always produces the same split and the parts always
    sum back to the total.
    """
    if not weights:
        raise InputError("split needs at least one weight", field=field)
    if any(weight < 0 for weight in weights):
        raise InputError("weights cannot be negative", field=field)
    total_weight = sum(weights)
    if total_weight == 0:
        raise InputError("weights cannot all be zero", field=field)
    shares: list[int] = []
    remainders: list[tuple[int, int]] = []
    for index, weight in enumerate(weights):
        share, remainder = divmod(total * weight, total_weight)
        shares.append(share)
        remainders.append((remainder, index))
    missing = total - sum(shares)
    ordered = sorted(remainders, key=lambda item: (-item[0], item[1]))
    for _, index in ordered[: abs(missing)]:
        shares[index] += 1 if missing > 0 else -1
    return tuple(shares)


@dataclass(frozen=True, slots=True, order=True)
class ExactScaled:
    """An exact integer count of the smallest unit of some measure."""

    units: int
    scale: ClassVar[int] = 1
    limit: ClassVar[int] = MAX_SCALED
    field_name: ClassVar[str] = "value"

    def __post_init__(self) -> None:
        check_scaled_int(self.units, limit=self.limit, field=self.field_name)

    @classmethod
    def parse(cls: type[Scaled], text: str, *, field: str | None = None) -> Scaled:
        """Parse a decimal string into this type's smallest unit."""
        return cls(parse_scaled(text, scale=cls.scale, field=field or cls.field_name))

    @classmethod
    def from_decimal(
        cls: type[Scaled],
        value: Decimal,
        *,
        rounding: Rounding | None = None,
        field: str | None = None,
    ) -> Scaled:
        """Convert a Decimal exactly, or under the rounding rule the caller names."""
        return cls(
            whole_units(value, scale=cls.scale, rounding=rounding, field=field or cls.field_name)
        )

    @classmethod
    def zero(cls: type[Scaled]) -> Scaled:
        return cls(0)

    def _combine(self: Scaled, other: Scaled, sign: int) -> Scaled:
        return type(self)(self.units + sign * other.units)

    def __add__(self: Scaled, other: Scaled) -> Scaled:
        return self._combine(other, 1)

    def __sub__(self: Scaled, other: Scaled) -> Scaled:
        return self._combine(other, -1)

    def __neg__(self: Scaled) -> Scaled:
        return type(self)(-self.units)

    def __abs__(self: Scaled) -> Scaled:
        return type(self)(abs(self.units))

    def __mul__(self: Scaled, factor: int) -> Scaled:
        if isinstance(factor, bool) or not isinstance(factor, int):
            raise InputError("value multiplies by whole numbers only", field="factor")
        return type(self)(self.units * factor)

    def is_zero(self) -> bool:
        return self.units == 0

    def is_negative(self) -> bool:
        return self.units < 0

    def is_positive(self) -> bool:
        return self.units > 0

    def format(self) -> str:
        """Render with the fewest digits that stay exact."""
        return format_scaled(self.units, scale=type(self).scale)

    def as_decimal(self) -> Decimal:
        return Decimal(self.units) / type(self).scale

    def split(self: Scaled, weights: Sequence[int]) -> tuple[Scaled, ...]:
        """Split in proportion to ``weights``, conserving every unit."""
        shares = split_proportional(self.units, weights, field=type(self).field_name)
        return tuple(type(self)(share) for share in shares)
