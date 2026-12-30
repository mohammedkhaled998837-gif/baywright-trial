"""The shape of a receipt document and its lines.

A receipt names one supplier and carries the lines that arrived. Its number is
the supplier's own delivery number, which is what an operator reads off the
paper, so it is normalised like every other code and refused if it is reused.

A line states a positive quantity. The lot code is optional because a supplier
that does not print one still delivers stock, but an item that carries a shelf
life needs an expiry date on the line: without it the lot could never be
allocated first-expired and a recall could not name the stock.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final

from pydantic import Field, field_validator

from baywright.spec.base import Code16, SpecModel, code_shape, normalise_code, zoned_shape

MAX_NOTE: Final[int] = 500
MAX_NUMBER: Final[int] = 16
MAX_LOT_CODE: Final[int] = 40


class ReceiptSpec(SpecModel):
    """A validated receipt header."""

    number: Code16
    supplier_id: str = Field(min_length=1, max_length=40)
    customer_id: str | None = Field(default=None, min_length=1, max_length=40)
    expected_at: datetime | None = None
    note: str | None = Field(default=None, max_length=MAX_NOTE)

    _number_shape = field_validator("number")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/",
            max_length=MAX_NUMBER,
            field="number",
            cannot_start_with="-/",
        )
    )

    _zoned = field_validator("expected_at")(zoned_shape(field="expected_at"))


class ReceiptLineSpec(SpecModel):
    """A validated receipt line."""

    item_id: str = Field(min_length=1, max_length=40)
    quantity_milli: int = Field(gt=0)
    lot_code: str | None = Field(default=None, max_length=MAX_LOT_CODE)
    expires_at: datetime | None = None

    @field_validator("lot_code")
    @classmethod
    def _lot_code_shape(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalise_code(
            value,
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_/",
            max_length=MAX_LOT_CODE,
            field="lot code",
            cannot_start_with=".-_/",
        )

    _zoned = field_validator("expires_at")(zoned_shape(field="expires_at"))
