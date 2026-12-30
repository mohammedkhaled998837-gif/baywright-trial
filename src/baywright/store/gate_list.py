"""
The sheet by the door: every supplier with a number to ring.

The gate does not read a partner record. It needs a list of names and numbers it can put on
the wall, so that a driver at the wrong entrance is a call rather than a walk round the
building looking for whoever booked the delivery.

Only live suppliers with a number are on it, because a row with no number is a row the gate
cannot use, and the page that chases missing numbers is a different one. The list is sorted
by name: it is read by somebody looking for a company they were told about, not by somebody
who knows the code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class GateRow:
    """One supplier the gate can ring: its code, its name and the number."""

    code: str
    name: str
    phone: str


def gate_list(tx: Transaction) -> list[GateRow]:
    """Every live supplier that carries a number, by name."""
    support.check_page_size(MAX_ROWS)
    rows = [
        GateRow(code=partner.code, name=partner.name, phone=partner.phone)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.SUPPLIER) and partner.phone
    ]
    return sorted(rows, key=lambda row: (row.name.lower(), row.code))
