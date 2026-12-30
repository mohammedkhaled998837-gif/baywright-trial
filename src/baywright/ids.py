"""Identifiers that sort by creation time and never collide.

Records are addressed by a prefixed ULID: a 48-bit millisecond timestamp and 80
bits of randomness in Crockford base32, for example
``itm_01JG7K3M9Q0V5T2R8WX4YZAB6C``. Sorting the identifiers sorts the records by
when they were created, which makes ledger reads cheap and makes a printed list
readable. The random half comes from an injected source so tests can pin it.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final, Protocol

from baywright.clock import Clock, SystemClock
from baywright.errors import InputError

ALPHABET: Final[str] = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ID_LENGTH: Final[int] = 26
_PREFIX = re.compile(r"^[a-z][a-z0-9]{1,7}$")
_ID = re.compile(rf"^[a-z][a-z0-9]{{1,7}}_[{ALPHABET}]{{{ID_LENGTH}}}$")
_MAX_TIMESTAMP_MS: Final[int] = (1 << 48) - 1


def _encode(value: int, length: int) -> str:
    digits = []
    for _ in range(length):
        value, remainder = divmod(value, 32)
        digits.append(ALPHABET[remainder])
    return "".join(reversed(digits))


def validate_prefix(prefix: str) -> str:
    """Check a record prefix such as ``itm`` or ``rct``."""
    if not _PREFIX.match(prefix):
        raise InputError(
            "identifier prefix must be 2-8 lowercase letters or digits, starting with a letter",
            field="prefix",
            value=prefix,
        )
    return prefix


def is_identifier(value: str) -> bool:
    """Whether ``value`` has the shape of an identifier this build issues."""
    return bool(_ID.match(value))


def encode_ulid(timestamp_ms: int, randomness: bytes) -> str:
    """Encode a millisecond timestamp and 10 random bytes as a 26-character ULID."""
    if not 0 <= timestamp_ms <= _MAX_TIMESTAMP_MS:
        raise InputError("timestamp is outside the ULID range", field="timestamp_ms")
    if len(randomness) != 10:
        raise InputError("ULID randomness must be 10 bytes", field="randomness")
    return _encode(timestamp_ms, 10) + _encode(int.from_bytes(randomness, "big"), 16)


class IdFactory(Protocol):
    """Issues identifiers for new records."""

    def new(self, prefix: str) -> str:
        """Return a fresh identifier with the given record prefix."""
        ...


def _secure_randomness(length: int) -> bytes:
    return secrets.token_bytes(length)


@dataclass(slots=True)
class UlidFactory:
    """Production identifiers: the injected clock plus a cryptographic random tail."""

    clock: Clock = field(default_factory=SystemClock)
    randomness: Callable[[int], bytes] = _secure_randomness

    def new(self, prefix: str) -> str:
        timestamp_ms = int(self.clock.now().timestamp() * 1000)
        return f"{validate_prefix(prefix)}_{encode_ulid(timestamp_ms, self.randomness(10))}"


@dataclass(slots=True)
class CounterIdFactory:
    """Deterministic identifiers for tests and fixtures.

    The counter is global to the factory, so two records of different kinds never
    share a suffix and a test failure names the same identifier on every run.
    """

    clock: Clock = field(default_factory=SystemClock)
    start: int = 1
    counter: int = 0

    def new(self, prefix: str) -> str:
        self.counter += 1
        value = self.start + self.counter - 1
        randomness = value.to_bytes(10, "big")
        stamp = int(self.clock.now().timestamp() * 1000)
        return f"{validate_prefix(prefix)}_{encode_ulid(stamp, randomness)}"
