"""The shape of a customer order and its lines.

An order names one customer and carries the lines that were ordered. Its number
is the warehouse's own reference, normalised like every other code and refused if
it is reused, because two orders under one number would be impossible to tell
apart on a pick list.

A line states a positive quantity and nothing else: the lot, the location and the
quantity that actually gets picked are decided by allocation against the ledger,
not typed into the demand.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final

from pydantic import Field, field_validator

from baywright.spec.base import Code16, SpecModel, code_shape, zoned_shape

MAX_NOTE: Final[int] = 500


class OrderSpec(SpecModel):
    """A validated order header."""

    number: Code16
    customer_id: str = Field(min_length=1, max_length=40)
    requested_at: datetime | None = None
    note: str | None = Field(default=None, max_length=MAX_NOTE)
    allow_over_limit: bool = False

    _number_shape = field_validator("number")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/",
            max_length=16,
            field="number",
            cannot_start_with="-/",
        )
    )
    _zoned = field_validator("requested_at")(zoned_shape(field="requested_at"))


class OrderLineSpec(SpecModel):
    """A validated order line: an item and how much of it was ordered."""

    item_id: str = Field(min_length=1, max_length=40)
    quantity_milli: int = Field(gt=0)
