"""Quantities: exact milli-units, refused precision, lossless splits."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from baywright.errors import InputError
from baywright.quantity import MILLI_PER_UNIT, Quantity, parse_decimal


def test_parse_scales_to_milli_units() -> None:
    assert Quantity.parse("1").milli == 1000
    assert Quantity.parse("2.5").milli == 2500
    assert Quantity.parse("0.001").milli == 1
    assert Quantity.parse("-4").milli == -4000


def test_parse_refuses_finer_than_a_milli_unit() -> None:
    with pytest.raises(InputError) as caught:
        Quantity.parse("1.0001")
    assert caught.value.details["field"] == "quantity"


@pytest.mark.parametrize("text", ["", "1,000", "1e3", "1.", ".5", "twelve", "+-1"])
def test_parse_refuses_shapes_that_are_not_quantities(text: str) -> None:
    with pytest.raises(InputError):
        Quantity.parse(text)


def test_from_decimal_is_exact_or_refuses() -> None:
    assert Quantity.from_decimal(Decimal("12.5")).milli == 12500
    with pytest.raises(InputError):
        Quantity.from_decimal(Decimal("0.0001"))


def test_arithmetic_keeps_milli_precision() -> None:
    total = Quantity.parse("0.1") + Quantity.parse("0.2")
    assert total.milli == 300
    assert (Quantity.parse("1") - Quantity.parse("0.999")).milli == 1
    assert (-Quantity(5)).milli == -5
    assert abs(Quantity(-5)).milli == 5
    assert (Quantity(3) * 2).milli == 6


def test_multiplication_refuses_a_non_integer_factor() -> None:
    with pytest.raises(InputError):
        _ = Quantity(3) * 1.5  # type: ignore[operator]


def test_format_drops_trailing_zeros() -> None:
    assert Quantity(12500).format() == "12.5"
    assert Quantity(1000).format() == "1"
    assert Quantity(1).format() == "0.001"
    assert Quantity(-1500).format() == "-1.5"


def test_predicates() -> None:
    assert Quantity.zero().is_zero()
    assert Quantity(-1).is_negative()
    assert Quantity(1).is_positive()
    assert not Quantity(1).is_zero()


def test_out_of_range_is_refused() -> None:
    with pytest.raises(InputError):
        Quantity(10**16)


def test_bool_is_refused_as_a_quantity() -> None:
    with pytest.raises(InputError):
        Quantity(True)


def test_as_decimal_matches_the_scaled_value() -> None:
    assert Quantity(2500).as_decimal() == Decimal("2.5")


def test_split_conserves_the_total() -> None:
    parts = Quantity(1000).split([1, 1, 1])
    assert [part.milli for part in parts] == [334, 333, 333]
    assert sum(part.milli for part in parts) == 1000


def test_split_gives_the_remainder_to_the_largest_weight() -> None:
    parts = Quantity(1000).split([1, 2])
    assert [part.milli for part in parts] == [333, 667]


def test_split_refuses_degenerate_weights() -> None:
    with pytest.raises(InputError):
        Quantity(1000).split([])
    with pytest.raises(InputError):
        Quantity(1000).split([0, 0])
    with pytest.raises(InputError):
        Quantity(1000).split([-1, 1])


def test_split_handles_a_negative_total() -> None:
    parts = Quantity(-1000).split([1, 1, 1])
    assert sum(part.milli for part in parts) == -1000


def test_ordering_follows_the_value() -> None:
    assert Quantity(1000) < Quantity(2000)
    assert max(Quantity(1000), Quantity(2000)) == Quantity(2000)


@given(st.integers(min_value=-(10**12), max_value=10**12))
def test_format_then_parse_returns_the_same_quantity(milli: int) -> None:
    assert Quantity.parse(Quantity(milli).format()).milli == milli


# At least one weight is positive: a split with no weight at all is refused by
# design, so the strategy never generates one instead of skipping on it.
WEIGHTS = st.tuples(
    st.integers(min_value=1, max_value=100),
    st.lists(st.integers(min_value=0, max_value=100), max_size=7),
).map(lambda pair: [pair[0], *pair[1]])


@given(st.integers(min_value=1, max_value=10**9), WEIGHTS)
def test_split_never_loses_a_milli_unit(total: int, weights: list[int]) -> None:
    parts = Quantity(total).split(weights)
    assert sum(part.milli for part in parts) == total


def test_one_unit_is_a_thousand_milli_units() -> None:
    assert MILLI_PER_UNIT == 1000


def test_a_decimal_that_is_not_a_number_is_refused() -> None:
    """Arithmetic that is neither money nor a quantity still has to be a decimal."""
    with pytest.raises(InputError, match="not a decimal number"):
        parse_decimal("twelve", field="rate")


def test_a_decimal_that_is_not_finite_is_refused() -> None:
    """NaN and infinity pass Decimal and fail every sum they touch, so they stop here."""
    for text in ("NaN", "Infinity", "-Infinity"):
        with pytest.raises(InputError, match="not a finite number"):
            parse_decimal(text, field="rate")


def test_a_decimal_keeps_its_exact_value() -> None:
    """7.25 is 7.25, not the nearest float to it."""
    assert parse_decimal(" 7.25 ", field="rate") == Decimal("7.25")
