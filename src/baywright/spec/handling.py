"""The shape of a handling tariff.

One price per unit for the work of receiving or of shipping, from a date. The
price is dated rather than edited so an old bill can still be recomputed from the
tariff that was in force when it was issued.
"""

from __future__ import annotations

from datetime import date

from pydantic import Field

from baywright.spec.base import SpecModel
from baywright.spec.enums import HandlingKind, RecordStatus


class HandlingRateSpec(SpecModel):
    """A validated handling rate."""

    document_kind: HandlingKind
    cents_per_unit: int = Field(ge=0)
    currency: str
    effective_from: date
    status: RecordStatus = RecordStatus.ACTIVE
