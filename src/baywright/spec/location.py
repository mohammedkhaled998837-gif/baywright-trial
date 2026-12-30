"""The shape of a storage location.

A location is a coordinate (aisle, bay, level), a capacity in milli-units, and a
set of mixing permissions. The mixing rules are validated against the lot limit
here, because a location that forbids mixing lots but allows two lots is a
contradiction that would make putaway arbitrary.
"""

from __future__ import annotations

from typing import Final

from pydantic import Field, field_validator, model_validator

from baywright.coordinates import Located
from baywright.quantity import Quantity
from baywright.spec.base import Code16, SpecModel, code_shape
from baywright.spec.enums import LocationKind, RecordStatus, StorageRequirement

MAX_CODE: Final[int] = 16
MAX_COORDINATE: Final[int] = 999
MAX_LEVEL: Final[int] = 99
MAX_LOTS: Final[int] = 100


class LocationSpec(Located, SpecModel):
    """A validated location record."""

    code: Code16
    kind: LocationKind = LocationKind.PICK
    aisle: int = Field(ge=0, le=MAX_COORDINATE)
    bay: int = Field(ge=0, le=MAX_COORDINATE)
    level: int = Field(ge=0, le=MAX_LEVEL)
    capacity: Quantity
    max_lots: int = Field(default=1, ge=1, le=MAX_LOTS)
    allow_mixed_items: bool = False
    allow_mixed_lots: bool = True
    storage_requirement: StorageRequirement | None = None
    status: RecordStatus = RecordStatus.ACTIVE

    _code_shape = field_validator("code")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-",
            max_length=MAX_CODE,
            field="code",
            cannot_start_with="-",
        )
    )

    @model_validator(mode="after")
    def _mixing_rules_agree_with_the_lot_limit(self) -> LocationSpec:
        if self.capacity.is_negative() or self.capacity.is_zero():
            raise ValueError("capacity must be greater than zero")
        if not self.allow_mixed_lots and self.max_lots != 1:
            raise ValueError("a location that forbids mixed lots holds exactly one lot")
        return self
