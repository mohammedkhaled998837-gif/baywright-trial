"""Money arithmetic: exact cents, explicit rounding, no silent fractions."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from baywright.errors import InputError
from baywright.money import Money, Rounding, format_rate, sum_money


def test_parse_reads_whole_and_fractional_amounts() -> None:
    assert Money.parse("12.34").cents == 1234
    assert Money.parse("12").cents == 1200
    assert Money.parse("0.05").cents == 5
    assert Money.parse("-3.5").cents == -350
    assert Money.parse("  7.25  ").cents == 725


def test_parse_refuses_a_third_decimal_place() -> None:
    with pytest.raises(InputError) as caught:
        Money.parse("12.345")
    assert caught.value.code == "input"
    assert caught.value.details["field"] == "amount"


@pytest.mark.parametrize("text", ["", "abc", "1,000.00", "1e5", "12.", ".5", "--1", "1.2.3"])
def test_parse_refuses_shapes_that_are_not_amounts(text: str) -> None:
    with pytest.raises(InputError):
        Money.parse(text)


def test_parse_refuses_a_non_text_value() -> None:
    with pytest.raises(InputError):
        Money.parse(12.5)  # type: ignore[arg-type]


def test_money_refuses_a_float_number_of_cents() -> None:
    with pytest.raises(InputError):
        Money(12.5)  # type: ignore[arg-type]


def test_money_refuses_a_boolean() -> None:
    with pytest.raises(InputError):
        Money(True)


def test_money_refuses_an_out_of_range_amount() -> None:
    with pytest.raises(InputError):
        Money(10**16)


def test_addition_and_subtraction_stay_exact() -> None:
    total = Money.parse("0.10") + Money.parse("0.20")
    assert total.cents == 30
    assert total.format() == "0.30"
    assert (Money.parse("5.00") - Money.parse("4.99")).cents == 1


def test_negation_and_absolute_value() -> None:
    assert (-Money(250)).cents == -250
    assert abs(Money(-250)).cents == 250


def test_multiplication_requires_a_whole_number() -> None:
    assert (Money(250) * 4).cents == 1000
    with pytest.raises(InputError):
        _ = Money(250) * 2.5  # type: ignore[operator]


def test_format_pads_single_digit_cents() -> None:
    assert Money(5).format() == "0.05"
    assert Money(-5).format() == "-0.05"
    assert Money(100).format() == "1.00"


def test_from_decimal_refuses_a_fraction_without_a_rule() -> None:
    with pytest.raises(InputError) as caught:
        Money.from_decimal(Decimal("1.005"))
    assert "rounding" in caught.value.message


@pytest.mark.parametrize(
    ("value", "rule", "expected"),
    [
        ("1.005", Rounding.HALF_UP, 101),
        ("1.004", Rounding.HALF_UP, 100),
        ("1.005", Rounding.HALF_EVEN, 100),
        ("1.015", Rounding.HALF_EVEN, 102),
        ("1.009", Rounding.DOWN, 100),
        ("1.001", Rounding.UP, 101),
        ("-1.005", Rounding.HALF_UP, -101),
    ],
)
def test_from_decimal_rounds_only_under_the_named_rule(
    value: str, rule: Rounding, expected: int
) -> None:
    assert Money.from_decimal(Decimal(value), rounding=rule).cents == expected


def test_from_decimal_refuses_a_non_finite_value() -> None:
    with pytest.raises(InputError):
        Money.from_decimal(Decimal("NaN"))


def test_scaled_applies_a_rate_with_an_explicit_rule() -> None:
    rate = Money.parse("0.07")
    assert rate.scaled(3, 1, rounding=Rounding.HALF_UP).cents == 21
    assert Money(1).scaled(1, 3, rounding=Rounding.HALF_UP).cents == 0
    assert Money(1).scaled(1, 3, rounding=Rounding.UP).cents == 1


def test_scaled_refuses_a_zero_denominator() -> None:
    with pytest.raises(InputError):
        Money(100).scaled(1, 0, rounding=Rounding.HALF_UP)


def test_allocate_keeps_the_total_and_gives_remainders_to_the_largest_parts() -> None:
    parts = Money(100).allocate([1, 1, 1])
    assert [part.cents for part in parts] == [34, 33, 33]
    assert sum_money(list(parts)).cents == 100


def test_allocate_is_stable_for_equal_weights() -> None:
    first = Money(101).allocate([5, 5, 5])
    second = Money(101).allocate([5, 5, 5])
    assert first == second
    assert sum_money(list(first)).cents == 101


def test_allocate_refuses_an_empty_or_all_zero_weight_list() -> None:
    with pytest.raises(InputError):
        Money(100).allocate([])
    with pytest.raises(InputError):
        Money(100).allocate([0, 0])
    with pytest.raises(InputError):
        Money(100).allocate([-1, 2])


def test_sum_of_an_empty_list_is_zero() -> None:
    assert sum_money([]).cents == 0


def test_format_rate_requires_a_positive_denominator() -> None:
    assert format_rate(1250, 1000) == "12.50 per 1000"
    with pytest.raises(InputError):
        format_rate(1250, 0)


@given(st.integers(min_value=-(10**12), max_value=10**12))
def test_parse_of_a_formatted_amount_is_the_original(cents: int) -> None:
    assert Money.parse(Money(cents).format()).cents == cents
