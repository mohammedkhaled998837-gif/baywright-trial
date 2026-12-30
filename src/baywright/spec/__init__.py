"""Declarations: enums, value shapes and the validation of input records.

A spec answers "is this record well formed?" and nothing else. It holds no SQL
and no rule that needs the rest of the warehouse to decide, so the same shapes
serve the command line, an importer and a test fixture.
"""

from baywright.spec.base import SpecModel, validate_spec
from baywright.spec.enums import (
    HandlingClass,
    LocationKind,
    LotStatus,
    PartnerRole,
    RecordStatus,
    StorageRequirement,
    UnitOfMeasure,
)

__all__ = [
    "HandlingClass",
    "LocationKind",
    "LotStatus",
    "PartnerRole",
    "RecordStatus",
    "SpecModel",
    "StorageRequirement",
    "UnitOfMeasure",
    "validate_spec",
]
