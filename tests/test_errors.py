"""The error contract: stable codes, documented exit statuses, JSON shape."""

from __future__ import annotations

import pytest

from baywright.errors import (
    EXIT_NEGATIVE,
    EXIT_UNUSABLE,
    BaywrightError,
    ConfigError,
    ConflictError,
    InputError,
    InvariantError,
    NotFoundError,
    PartialResultError,
    StateError,
    StorageError,
    UnsupportedError,
    UsageError,
    registered_errors,
)


def test_every_code_is_unique() -> None:
    codes = [error.code for error in registered_errors().values()]
    assert len(codes) == len(set(codes))


def test_every_subclass_is_reachable_from_the_registry() -> None:
    registry = registered_errors()
    for error_class in (
        UsageError,
        InputError,
        ConfigError,
        NotFoundError,
        StorageError,
        UnsupportedError,
        ConflictError,
        StateError,
        InvariantError,
        PartialResultError,
    ):
        assert registry[error_class.code] is error_class


def test_exit_statuses_follow_the_three_value_contract() -> None:
    assert UsageError.exit_status == EXIT_UNUSABLE
    assert InputError.exit_status == EXIT_UNUSABLE
    assert NotFoundError.exit_status == EXIT_UNUSABLE
    assert StorageError.exit_status == EXIT_UNUSABLE
    assert ConflictError.exit_status == EXIT_NEGATIVE
    assert StateError.exit_status == EXIT_NEGATIVE
    assert InvariantError.exit_status == EXIT_NEGATIVE
    assert PartialResultError.exit_status == EXIT_NEGATIVE


def test_message_and_details_survive_the_round_trip() -> None:
    error = InputError("quantity is not a number", field="quantity", value="many")
    payload = error.to_dict()
    assert payload["error"] == "input"
    assert payload["message"] == "quantity is not a number"
    assert payload["exit_status"] == EXIT_UNUSABLE
    assert payload["details"] == {"field": "quantity", "value": "many"}


def test_details_are_omitted_when_there_are_none() -> None:
    payload = StorageError("database is locked").to_dict()
    assert "details" not in payload


def test_details_are_copied_not_aliased() -> None:
    details: dict[str, object] = {"field": "sku"}
    error = BaywrightError("bad", **details)  # type: ignore[arg-type]
    details["field"] = "changed"
    assert error.details["field"] == "sku"


def test_an_error_is_an_exception_with_the_message() -> None:
    with pytest.raises(BaywrightError) as caught:
        raise InvariantError("capacity exceeded", location="A-01-01")
    assert str(caught.value) == "capacity exceeded"
    assert caught.value.details["location"] == "A-01-01"
