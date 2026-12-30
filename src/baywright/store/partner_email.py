"""
Setting or clearing the address a partner is written to.

The address is only set when the record is created. A customer that changes bookkeeper, a
supplier that moves to a shared inbox, a typo found weeks later: none of them could be
fixed, so the wrong address stayed on the record and the bills kept going to it. Correcting
a name was possible; correcting where the post goes was not.

The new address is validated as one, and an empty one clears it, which is honest about a
partner nobody can write to rather than leaving a wrong address in place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.spec.base import validate_spec
from baywright.spec.partner import PartnerSpec
from baywright.store import audit, partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class AddressChange:
    """One change to where a partner is written: the code, the old address and the new one."""

    code: str
    before: str
    after: str


def set_email(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    email: str | None,
) -> AddressChange:
    """Record a new address for a partner, or clear it when none is given."""
    current = partners.require(tx, partner_id)
    cleaned = None if email is None or not email.strip() else email.strip()
    if cleaned is not None:
        spec = validate_spec(
            PartnerSpec,
            code=current.code,
            name=current.name,
            roles=[role.value for role in current.roles],
            email=cleaned,
        )
        cleaned = spec.email
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="email",
        value=cleaned,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="partner.email",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "before": current.email or "", "after": cleaned or ""},
    )
    return AddressChange(code=current.code, before=current.email or "", after=cleaned or "")
