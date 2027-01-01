"""Basis points for reports that round halves up."""

from baywright.money import Money
from baywright.scaled import Rounding

BASIS_POINTS = 10_000


def share_of(part: int, whole: int) -> int:
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )


def money_share(part: Money, whole: Money) -> int:
    return share_of(part.cents, whole.cents)
