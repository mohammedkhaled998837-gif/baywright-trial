"""The shape of a trading partner: a supplier, a customer or a carrier.

One partner record can hold several roles, because the same company often sells
to the warehouse and collects its pallets. The roles are a set, so a duplicate
role in the input is not an error to guess at: it is removed before validation
and the record keeps one of each.
"""

from __future__ import annotations

import re
from typing import Final

from pydantic import Field, field_validator

from baywright.spec.base import Code16, SpecModel, code_shape
from baywright.spec.enums import PartnerRole, RecordStatus

MAX_CODE: Final[int] = 16
MAX_NAME: Final[int] = 160
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class PartnerSpec(SpecModel):
    """A validated partner record."""

    code: Code16
    name: str = Field(min_length=1, max_length=MAX_NAME)
    roles: tuple[PartnerRole, ...]
    email: str | None = None
    status: RecordStatus = RecordStatus.ACTIVE

    _code_shape = field_validator("code")(
        code_shape(
            allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-",
            max_length=MAX_CODE,
            field="code",
            cannot_start_with="-",
        )
    )

    @field_validator("roles")
    @classmethod
    def _at_least_one_role(cls, value: tuple[PartnerRole, ...]) -> tuple[PartnerRole, ...]:
        unique: list[PartnerRole] = []
        for role in value:
            if role not in unique:
                unique.append(role)
        if not unique:
            raise ValueError("a partner needs at least one role")
        return tuple(sorted(unique, key=lambda role: role.value))

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _EMAIL.match(cleaned):
            raise ValueError("email is not an address")
        return cleaned.lower()

    def has_role(self, role: PartnerRole) -> bool:
        """Whether this partner plays a given role."""
        return role in self.roles
