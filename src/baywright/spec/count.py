"""The shape of a cycle count and its lines.

A count names one location and the day it was walked. Each line records what the
ledger said was there and what the counter found; a line with no counted quantity
is not zero, it is a line nobody has looked at yet, which is why the two are
different columns rather than one defaulting to the other.

A count posts only when every line has been counted. A sheet with a forgotten
line would otherwise post as "no variance" and quietly certify stock nobody
checked.
"""

from __future__ import annotations

from typing import Final

from pydantic import Field, field_validator

from baywright.spec.base import Code16, SpecModel, code_shape

MAX_NOTE: Final[int] = 500
MAX_NUMBER: Final[int] = 16


class CountSpec(SpecModel):
    """A validated cycle count header."""

    number: Code16
    location_id: str = Field(min_length=1, max_length=40)
    note: str | None = Field(default=None, max_length=MAX_NOTE)

    _number_shape = field_validator("number")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/",
            max_length=MAX_NUMBER,
            field="number",
            cannot_start_with="-/",
        )
    )


class CountLineSpec(SpecModel):
    """A validated cycle count line: what was expected and what was found."""

    item_id: str = Field(min_length=1, max_length=40)
    lot_id: str | None = Field(default=None, max_length=40)
    expected_milli: int = Field(ge=0)
    counted_milli: int | None = Field(default=None, ge=0)
