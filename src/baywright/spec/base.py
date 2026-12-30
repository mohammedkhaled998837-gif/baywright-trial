"""The shared base for input shapes, and one place that turns a bad record into an error.

Pydantic reports a validation failure as a list of problems. Baywright reports it
as one :class:`InputError` carrying that list, so a caller sees the same error
shape whether the value came from a flag, a CSV row or a test.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from baywright.errors import InputError

Model = TypeVar("Model", bound="SpecModel")


class SpecModel(BaseModel):
    """A frozen, strict input record: no unknown fields, no silent coercion."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


def validate_spec(model: type[Model], /, **data: Any) -> Model:
    """Build a spec from raw input, raising a typed error that lists every problem."""
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise InputError(
            f"{model.__name__} is not valid",
            problems=[
                {
                    "field": ".".join(str(part) for part in error["loc"]) or "record",
                    "problem": error["msg"],
                    "value": str(error["input"]),
                }
                for error in exc.errors()
            ],
        ) from exc


def normalise_code(
    value: str,
    *,
    allowed: str,
    max_length: int,
    field: str,
    cannot_start_with: str,
) -> str:
    """Normalise an uppercase code such as an SKU, a location code or a lot code.

    One rule for every code in the system: trimmed, upper case, drawn from a
    caller-supplied alphabet, and never starting with a separator. Each record
    names its own alphabet, which is the only part that differs.
    """
    code = value.strip().upper()
    if not code:
        raise ValueError(f"{field} cannot be blank")
    if len(code) > max_length:
        raise ValueError(f"{field} is longer than {max_length} characters")
    if code[0] in cannot_start_with:
        raise ValueError(f"{field} cannot start with one of {cannot_start_with}")
    if any(character not in allowed for character in code):
        raise ValueError(f"{field} may only use {allowed}")
    return code


def zoned_shape(*, field: str) -> Callable[[datetime | None], datetime | None]:
    """Build the validator that refuses a timestamp without a timezone.

    A stored timestamp is always absolute. Accepting a naive one would make the
    meaning depend on whichever machine read it back.
    """

    def validate(value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError(f"{field} needs a timezone")
        return value

    return validate


def code_shape(
    *, allowed: str, max_length: int, field: str, cannot_start_with: str
) -> Callable[[str], str]:
    """Build the field validator that normalises one kind of code.

    Each record declares its own alphabet and length; the rule itself lives in
    :func:`normalise_code`, so two records cannot drift apart on what a valid
    code looks like.
    """

    def validate(value: str) -> str:
        return normalise_code(
            value,
            allowed=allowed,
            max_length=max_length,
            field=field,
            cannot_start_with=cannot_start_with,
        )

    return validate


# Codes share one bound: short enough to print in a column, long enough for a
# supplier's own reference. A spec that needs another bound declares its own.
Code16 = Annotated[str, Field(min_length=1, max_length=16)]
