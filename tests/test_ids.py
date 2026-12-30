"""Identifiers: sortable, prefixed, deterministic where a test needs it."""

from __future__ import annotations

from datetime import timedelta

import pytest

from baywright.clock import FixedClock
from baywright.errors import InputError
from baywright.ids import (
    ALPHABET,
    ID_LENGTH,
    CounterIdFactory,
    UlidFactory,
    encode_ulid,
    is_identifier,
    validate_prefix,
)


def test_a_new_identifier_has_the_prefix_and_shape(ids: CounterIdFactory) -> None:
    value = ids.new("itm")
    assert value.startswith("itm_")
    assert len(value) == len("itm_") + ID_LENGTH
    assert is_identifier(value)
    assert set(value.split("_", 1)[1]) <= set(ALPHABET)


def test_identifiers_sort_by_creation_time(clock: FixedClock) -> None:
    factory = CounterIdFactory(clock=clock)
    first = factory.new("itm")
    clock.advance(seconds=5)
    second = factory.new("itm")
    assert first < second


def test_counter_factory_is_deterministic(clock: FixedClock) -> None:
    left = CounterIdFactory(clock=clock)
    right = CounterIdFactory(clock=clock)
    assert [left.new("rct") for _ in range(3)] == [right.new("rct") for _ in range(3)]


def test_counter_never_repeats_across_record_kinds(clock: FixedClock) -> None:
    factory = CounterIdFactory(clock=clock)
    values = {factory.new("itm"), factory.new("loc"), factory.new("itm")}
    assert len(values) == 3


def test_ulid_factory_uses_injected_randomness(clock: FixedClock) -> None:
    factory = UlidFactory(clock=clock, randomness=lambda length: b"\x01" * length)
    assert factory.new("itm").endswith(
        encode_ulid(int(clock.now().timestamp() * 1000), b"\x01" * 10)
    )


def test_two_ulid_identifiers_differ(clock: FixedClock) -> None:
    factory = UlidFactory(clock=clock)
    assert factory.new("itm") != factory.new("itm")


@pytest.mark.parametrize("prefix", ["", "I", "ITM", "1tm", "itm_", "toolongprefix", "it m"])
def test_invalid_prefixes_are_refused(prefix: str) -> None:
    with pytest.raises(InputError):
        validate_prefix(prefix)


def test_valid_prefixes_are_accepted() -> None:
    assert validate_prefix("itm") == "itm"
    assert validate_prefix("loc12") == "loc12"


def test_is_identifier_rejects_other_shapes() -> None:
    assert not is_identifier("ITM_01JG7K3M9Q0V5T2R8WX4YZAB6C")
    assert not is_identifier("itm_short")
    assert not is_identifier("")


def test_encode_ulid_refuses_an_impossible_timestamp() -> None:
    with pytest.raises(InputError):
        encode_ulid(-1, b"\x00" * 10)


def test_encode_ulid_refuses_the_wrong_amount_of_randomness() -> None:
    with pytest.raises(InputError):
        encode_ulid(1, b"\x00" * 9)


def test_identifiers_of_a_different_millisecond_differ(clock: FixedClock) -> None:
    factory = CounterIdFactory(clock=clock)
    first = factory.new("itm")
    clock.instant = clock.now() + timedelta(milliseconds=1)
    second = factory.new("itm")
    assert first < second
