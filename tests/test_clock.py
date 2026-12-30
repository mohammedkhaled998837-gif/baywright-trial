"""The injected clock and the storage rendering of instants."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from baywright.clock import (
    FixedClock,
    SystemClock,
    day_of,
    day_start,
    ensure_utc,
    from_text,
    local_date,
    to_text,
)
from baywright.errors import InputError


def test_fixed_clock_returns_the_pinned_instant(clock: FixedClock) -> None:
    assert clock.now() == datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def test_fixed_clock_advances_by_a_delta(clock: FixedClock) -> None:
    moved = clock.advance(minutes=90)
    assert moved == datetime(2026, 3, 1, 10, 30, tzinfo=timezone.utc)
    assert clock.now() == moved


def test_fixed_clock_can_jump_to_an_instant(clock: FixedClock) -> None:
    target = datetime(2027, 1, 2, 3, 4, tzinfo=timezone.utc)
    assert clock.set(target) == target
    assert clock.now() == target


def test_fixed_clock_refuses_a_naive_instant() -> None:
    with pytest.raises(InputError):
        FixedClock(datetime(2026, 1, 1))  # noqa: DTZ001


def test_ensure_utc_converts_a_zoned_value() -> None:
    plus_two = timezone(timedelta(hours=2))
    moment = datetime(2026, 3, 1, 11, 0, tzinfo=plus_two)
    assert ensure_utc(moment) == datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def test_ensure_utc_refuses_a_naive_value() -> None:
    with pytest.raises(InputError) as caught:
        ensure_utc(datetime(2026, 3, 1, 9, 0))  # noqa: DTZ001
    assert caught.value.details["field"] == "timestamp"


def test_to_text_and_from_text_round_trip(clock: FixedClock) -> None:
    moment = clock.now()
    assert from_text(to_text(moment)) == moment


def test_to_text_sorts_chronologically(clock: FixedClock) -> None:
    earlier = to_text(clock.now())
    later = to_text(clock.now() + timedelta(seconds=1))
    assert earlier < later


def test_to_text_normalises_to_utc() -> None:
    plus_two = timezone(timedelta(hours=2))
    rendered = to_text(datetime(2026, 3, 1, 11, 0, tzinfo=plus_two))
    assert rendered == "2026-03-01T09:00:00.000000+00:00"


def test_from_text_refuses_a_value_that_is_not_an_instant() -> None:
    with pytest.raises(InputError):
        from_text("yesterday")


def test_system_clock_returns_an_aware_utc_instant() -> None:
    moment = SystemClock().now()
    assert moment.tzinfo == timezone.utc
    assert moment.year >= 2026


def test_local_date_applies_the_facility_offset(clock: FixedClock) -> None:
    assert local_date(clock) == date(2026, 3, 1)
    assert local_date(clock, offset_hours=-10) == date(2026, 2, 28)
    assert local_date(clock, offset_hours=+16) == date(2026, 3, 2)


def test_the_warehouse_day_of_a_late_instant_is_the_next_day() -> None:
    late = datetime(2026, 3, 1, 22, 30, tzinfo=timezone.utc)
    assert day_of(late) == date(2026, 3, 1)
    assert day_of(late, offset_hours=3) == date(2026, 3, 2)


def test_a_day_starts_at_the_warehouse_midnight_not_at_utc_midnight() -> None:
    start = day_start(date(2026, 3, 2), offset_hours=3)
    assert start == datetime(2026, 3, 1, 21, 0, tzinfo=timezone.utc)
    assert day_of(start, offset_hours=3) == date(2026, 3, 2)
    assert day_of(start - timedelta(microseconds=1), offset_hours=3) == date(2026, 3, 1)
