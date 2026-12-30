"""
Setting or clearing the number a partner is rung on.

The email address is where the paperwork goes; the telephone number is how a warehouse
settles the thing the paperwork cannot: a delivery at the wrong gate, a pallet that arrived
short, a driver who needs directions. Nothing recorded it, so it lived in whoever answered
the phone.

An empty number clears it. That is honest about a partner nobody can ring, and the pages
that list missing numbers can then find them, which a wrong number left in place would hide.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import InputError
from baywright.ids import IdFactory
from baywright.store import audit, partners, support

MAX_ROWS: Final[int] = 500
MIN_DIGITS: Final[int] = 6
MAX_DIGITS: Final[int] = 20


@dataclass(frozen=True, slots=True)
class NumberChange:
    """One change to a partner's number: the code, the old number and the new one."""

    code: str
    before: str
    after: str


def clean(number: str | None, *, field: str = "phone") -> str | None:
    """A number as stored: digits, spaces, dashes and a leading plus, or nothing.

    A number is typed off a signature or read down a telephone, so spaces and dashes come with it.
    They are kept, because a person reads the number back the way it was written, but anything else
    is refused: a letter in a telephone number is a typo that would be dialled later.
    """
    if number is None or not number.strip():
        return None
    text = number.strip()
    body = text.removeprefix("+")
    allowed = set("0123456789 -")
    if not set(body) <= allowed:
        raise InputError(
            "a telephone number holds digits, spaces and dashes", field=field, value=text
        )
    digits = [character for character in body if character.isdigit()]
    if not MIN_DIGITS <= len(digits) <= MAX_DIGITS:
        raise InputError(
            "a telephone number needs between 6 and 20 digits", field=field, value=text
        )
    return text


def set_phone(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    phone: str | None,
) -> NumberChange:
    """Record a new number for a partner, or clear it when none is given."""
    current = partners.require(tx, partner_id)
    cleaned = clean(phone)
    support.set_column(
        tx,
        table="partner",
        identifier=current.id,
        column="phone",
        value=cleaned,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="partner.phone",
        entity="partner",
        entity_id=current.id,
        detail={"code": current.code, "before": current.phone or "", "after": cleaned or ""},
    )
    return NumberChange(code=current.code, before=current.phone or "", after=cleaned or "")
