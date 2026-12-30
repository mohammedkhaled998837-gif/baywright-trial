"""The shape of an inventory lot.

A lot ties stock to the delivery it came from, which is what makes first-expired
and first-received allocation possible and what lets a recall name the affected
stock. Expiry must follow receipt: a lot that expires before it arrived is a
typing mistake, and accepting it would put a negative shelf life into every
report that sorts by expiry.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final

from pydantic import Field, field_validator, model_validator

from baywright.spec.base import SpecModel, code_shape, zoned_shape
from baywright.spec.enums import LotStatus

MAX_CODE: Final[int] = 40


class LotSpec(SpecModel):
    """A validated lot record."""

    code: str = Field(min_length=1, max_length=MAX_CODE)
    item_id: str = Field(min_length=1, max_length=40)
    supplier_id: str | None = Field(default=None, max_length=40)
    received_at: datetime
    expires_at: datetime | None = None
    status: LotStatus = LotStatus.AVAILABLE

    _code_shape = field_validator("code")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_/",
            max_length=MAX_CODE,
            field="lot code",
            cannot_start_with=".-_/",
        )
    )

    _zoned = field_validator("received_at", "expires_at")(zoned_shape(field="timestamp"))

    @model_validator(mode="after")
    def _expiry_follows_receipt(self) -> LotSpec:
        if self.expires_at is not None and self.expires_at <= self.received_at:
            raise ValueError("expires_at must be after received_at")
        return self

    @property
    def is_expiring(self) -> bool:
        """Whether this lot carries an expiry date at all."""
        return self.expires_at is not None
