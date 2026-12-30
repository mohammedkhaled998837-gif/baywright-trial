"""Typed errors with stable codes and the documented exit-status contract.

Every failure a user can provoke is reported through a subclass of
:class:`BaywrightError`. The code is stable across releases so scripts can branch
on it; the message is for people and may change. The exit status uses three
values only: ``0`` the question was answered, ``1`` the answer is negative or
partial, ``2`` the input or the environment could not be used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

EXIT_OK: Final[int] = 0
EXIT_NEGATIVE: Final[int] = 1
EXIT_UNUSABLE: Final[int] = 2

JsonScalar = str | int | bool | None
JsonValue = JsonScalar | Sequence["JsonValue"] | Mapping[str, "JsonValue"]


class BaywrightError(Exception):
    """Base class for every error Baywright reports instead of crashing on."""

    code: str = "internal"
    exit_status: int = EXIT_UNUSABLE

    def __init__(self, message: str, **details: JsonValue) -> None:
        super().__init__(message)
        self.message = message
        self.details: dict[str, JsonValue] = dict(details)

    def to_dict(self) -> dict[str, JsonValue]:
        payload: dict[str, JsonValue] = {
            "error": self.code,
            "message": self.message,
            "exit_status": self.exit_status,
        }
        if self.details:
            payload["details"] = dict(self.details)
        return payload


class UsageError(BaywrightError):
    """The command line itself is wrong: an impossible flag combination, a missing one."""

    code = "usage"
    exit_status = EXIT_UNUSABLE


class InputError(BaywrightError):
    """A supplied value cannot be used: unparseable, out of range, or the wrong type."""

    code = "input"
    exit_status = EXIT_UNUSABLE


class ConfigError(BaywrightError):
    """The configuration file or environment is unusable."""

    code = "config"
    exit_status = EXIT_UNUSABLE


class NotFoundError(BaywrightError):
    """A referenced record does not exist."""

    code = "not_found"
    exit_status = EXIT_UNUSABLE


class StorageError(BaywrightError):
    """The database could not be opened, migrated or written."""

    code = "storage"
    exit_status = EXIT_UNUSABLE


class UnsupportedError(BaywrightError):
    """The request is well formed but this build does not implement it."""

    code = "unsupported"
    exit_status = EXIT_UNUSABLE


class ConflictError(BaywrightError):
    """The request collides with the current state: duplicate key, stale version."""

    code = "conflict"
    exit_status = EXIT_NEGATIVE


class StateError(BaywrightError):
    """A state transition was attempted that the workflow does not allow."""

    code = "state"
    exit_status = EXIT_NEGATIVE


class InvariantError(BaywrightError):
    """A domain invariant would be broken: negative stock, capacity, mixing rules."""

    code = "invariant"
    exit_status = EXIT_NEGATIVE


class PartialResultError(BaywrightError):
    """Part of the request could be answered and part could not.

    Raised only after the answerable part has been committed or returned, so the
    caller always learns what was and was not done.
    """

    code = "partial"
    exit_status = EXIT_NEGATIVE


def registered_errors() -> dict[str, type[BaywrightError]]:
    """Map every error code to its class, for documentation and tests."""
    found: dict[str, type[BaywrightError]] = {}
    pending: list[type[BaywrightError]] = [BaywrightError]
    while pending:
        current = pending.pop()
        found[current.code] = current
        pending.extend(current.__subclasses__())
    return found
