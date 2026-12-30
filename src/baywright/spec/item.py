"""The shape of a stock item.

An item says how it is counted, how it must be handled and where it may be
stored. Those three facts drive putaway, allocation and billing, so they are
validated together: a case-counted item without a case size, or a case size on an
item counted in kilograms, is a record that would make a later rule guess.
"""

from __future__ import annotations

from typing import Final

from pydantic import Field, field_validator, model_validator

from baywright.spec.base import SpecModel, code_shape
from baywright.spec.enums import HandlingClass, RecordStatus, StorageRequirement, UnitOfMeasure

MAX_SKU: Final[int] = 32
MAX_NAME: Final[int] = 120
MAX_WEIGHT_GRAMS: Final[int] = 10**9
MAX_SHELF_LIFE_DAYS: Final[int] = 3650


class ItemSpec(SpecModel):
    """A validated item record."""

    sku: str = Field(min_length=1, max_length=MAX_SKU)
    name: str = Field(min_length=1, max_length=MAX_NAME)
    uom: UnitOfMeasure = UnitOfMeasure.EACH
    handling_class: HandlingClass = HandlingClass.STANDARD
    storage_requirement: StorageRequirement = StorageRequirement.AMBIENT
    weight_grams: int | None = Field(default=None, ge=0, le=MAX_WEIGHT_GRAMS)
    units_per_case: int | None = Field(default=None, ge=2, le=100_000)
    shelf_life_days: int | None = Field(default=None, ge=1, le=MAX_SHELF_LIFE_DAYS)
    status: RecordStatus = RecordStatus.ACTIVE

    _sku_shape = field_validator("sku")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_",
            max_length=MAX_SKU,
            field="sku",
            cannot_start_with=".-_",
        )
    )

    @field_validator("name")
    @classmethod
    def _name_shape(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("name cannot be blank")
        return cleaned

    @model_validator(mode="after")
    def _case_size_matches_the_unit(self) -> ItemSpec:
        if self.uom is UnitOfMeasure.CASE and self.units_per_case is None:
            raise ValueError("a case-counted item needs units_per_case")
        if self.uom is not UnitOfMeasure.CASE and self.units_per_case is not None:
            raise ValueError("units_per_case only applies to an item counted in cases")
        return self

    @property
    def is_perishable(self) -> bool:
        """Whether the item carries a shelf life and therefore needs expiry tracking."""
        return self.shelf_life_days is not None
