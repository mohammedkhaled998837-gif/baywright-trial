"""Money as exact integer cents.

Every amount Baywright stores is an integer number of cents in one configured
currency. Parsing accepts a plain decimal string and refuses anything that would
need a fraction of a cent, so a total is never quietly rounded away from the sum
of its parts. Where a calculation genuinely produces a fraction (a per-unit rate
times a quantity, a tax rate), the caller names the rounding rule explicitly.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from baywright.errors import InputError
from baywright.scaled import ExactScaled, Rounding, whole_units

CENTS_PER_UNIT: Final[int] = 100
MAX_CENTS: Final[int] = 10**15


class Money(ExactScaled):
    """An exact amount in cents."""

    scale = CENTS_PER_UNIT
    limit = MAX_CENTS
    field_name = "amount"

    @property
    def cents(self) -> int:
        """The amount in whole cents."""
        return self.units

    def scaled(self, numerator: int, denominator: int, *, rounding: Rounding) -> Money:
        """Multiply the amount by ``numerator / denominator`` under a stated rule.

        Used for rate arithmetic such as cents-per-unit times a quantity, where a
        fraction of a cent is unavoidable and the rule is part of the tariff.
        """
        if denominator == 0:
            raise InputError("cannot scale an amount by zero", field="denominator")
        exact = Decimal(self.units) * Decimal(numerator) / Decimal(denominator)
        return Money(whole_units(exact, scale=1, rounding=rounding, field=self.field_name))

    def allocate(self, weights: list[int]) -> tuple[Money, ...]:
        """Split an amount across weighted parts, conserving every cent.

        Money is allocated and quantities are split: the two names keep a
        caller's intent readable at the call site.
        """
        return self.split(weights)

    def format(self) -> str:
        """Render always with two decimals, so a money column lines up."""
        sign = "-" if self.units < 0 else ""
        whole, remainder = divmod(abs(self.units), CENTS_PER_UNIT)
        return f"{sign}{whole}.{remainder:02d}"


def sum_money(amounts: list[Money]) -> Money:
    """Total a list of amounts, with the empty list totalling zero."""
    total = 0
    for amount in amounts:
        total += amount.units
    return Money(total)


def format_rate(cents: int, per: int = 1) -> str:
    """Render a unit rate such as ``12.50 per 1000`` for reports."""
    if per <= 0:
        raise InputError("rate denominator must be positive", field="per")
    return f"{Money(cents).format()} per {per}"


__all__ = ["CENTS_PER_UNIT", "MAX_CENTS", "Money", "Rounding", "format_rate", "sum_money"]
