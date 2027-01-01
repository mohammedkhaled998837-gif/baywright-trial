"""
Time is injected, never read from the environment inside domain code.

Every rule that depends on "now" takes a :class:`Clock` so tests can pin the instant and a
replay of a historical day stays reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Protocol

from baywright.errors import InputError


class Clock(Protocol):
    """A source of the current instant."""

    def now(self) -> datetime:
        """Return the current instant as an aware UTC datetime."""
        ...


def ensure_utc(moment: datetime) -> datetime:
    """Return ``moment`` in UTC, refusing a naive value instead of guessing an offset."""
    if moment.tzinfo is None:
        raise InputError("timestamp has no timezone", field="timestamp")
    return moment.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class SystemClock:
    """The real clock."""

    def now(self) -> datetime:
        return datetime.now(tz=timezone.utc)


@dataclass(slots=True)
class FixedClock:
    """A clock frozen at a chosen instant, used by tests and by replay tooling."""

    instant: datetime = field(default_factory=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc))

    def __post_init__(self) -> None:
        self.instant = ensure_utc(self.instant)

    def now(self) -> datetime:
        return self.instant

    def advance(self, **delta: float) -> datetime:
        """Move the frozen instant forward by a timedelta keyword argument."""
        self.instant = self.instant + timedelta(**delta)
        return self.instant

    def set(self, instant: datetime) -> datetime:
        """Jump to an explicit instant."""
        self.instant = ensure_utc(instant)
        return self.instant


def local_date(clock: Clock, *, offset_hours: int = 0) -> date:
    """The calendar date at the clock's instant, shifted by a fixed UTC offset.

    Warehouse storage is billed per calendar day in the facility's own zone, so
    the offset is explicit configuration rather than the machine's locale.
    """
    return (clock.now() + timedelta(hours=offset_hours)).date()


def day_of(moment: datetime, *, offset_hours: int = 0) -> date:
    """The warehouse day an instant falls on, given how far its day sits from UTC.

    A row written at 22:30 UTC belongs to the next day in a facility three hours ahead, so reading
    ``moment.date()`` puts it on yesterday's report: the evening's receipts vanish from today and a
    payment made in the evening reads as late. Every age, delay and window comparison goes through
    this function, so the calendar it uses is the warehouse's, not UTC's.
    """
    return (ensure_utc(moment) + timedelta(hours=offset_hours)).date()


LAST_MOMENT = time(23, 59, 59)


def expiry_day(moment: datetime, *, offset_hours: int) -> date:
    """CLI date labels use 23:59:59 UTC. Exact timestamps use the warehouse calendar."""
    utc = ensure_utc(moment)
    if utc.time() == LAST_MOMENT:
        return utc.date()
    return day_of(utc, offset_hours=offset_hours)


def day_start(day: date, *, offset_hours: int = 0) -> datetime:
    """The instant a warehouse day begins, in UTC.

    A window is two instants, not two dates: half-open from this one to the next day's, so a row
    written at 23:59 local is inside the window and the one written a minute later is not.
    """
    return datetime.combine(day, time.min, tzinfo=timezone.utc) - timedelta(hours=offset_hours)


def to_text(moment: datetime) -> str:
    """Render an instant for storage: UTC, microsecond precision, sortable as text."""
    return ensure_utc(moment).isoformat(timespec="microseconds")


def from_text(text: str) -> datetime:
    """Parse an instant written by :func:`to_text`."""
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as exc:
        raise InputError("stored timestamp is not an ISO 8601 instant", value=text) from exc
    return ensure_utc(moment)


def optional_text(value: datetime | None) -> str | None:
    """Render a timestamp for storage, keeping an absent one absent."""
    return None if value is None else to_text(value)


def day_from_text(text: str, *, field: str) -> date:
    """Require the calendar spelling, including the two hyphens."""
    try:
        day = date.fromisoformat(text)
    except ValueError as exc:
        raise InputError("date is not in YYYY-MM-DD form", field=field, value=text) from exc
    if day.isoformat() != text:
        raise InputError("date is not in YYYY-MM-DD form", field=field, value=text)
    return day
