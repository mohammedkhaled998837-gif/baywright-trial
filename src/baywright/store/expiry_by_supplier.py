"""
Which supplier's stock is the stock that is about to go off.

Expiring stock is a loss whoever sent it, but the conversation is with one supplier: the one
whose dates are shortest on arrival. Adding the expiring lots up per supplier says whether
the problem is the whole delivery book or one company shipping what it could not sell.

The window is the same one the expiry page uses, and a lot with no supplier is counted under
nobody rather than dropped, because stock nobody can attribute is still stock about to be
written off.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import expiry_soon, partners
from baywright.store import lots as lot_store
from baywright.store.history import historical

UNKNOWN: Final[str] = "no supplier"


@dataclass(frozen=True, slots=True)
class SupplierExpiry:
    """One supplier: how many lots expire in the window and how much stock that is."""

    supplier: str
    lots: int
    quantity: Quantity
    soonest: date


@dataclass(frozen=True, slots=True)
class ExpiryBySupplier:
    """Every supplier with stock expiring in the window, the soonest date first."""

    as_of: date
    within_days: int
    suppliers: list[SupplierExpiry]

    @property
    def quantity(self) -> Quantity:
        """How much stock expires inside the window."""
        total = Quantity.zero()
        for supplier in self.suppliers:
            total = total + supplier.quantity
        return total


@historical
def report(
    tx: Transaction,
    *,
    as_of: date,
    within_days: int = expiry_soon.DEFAULT_DAYS,
    limit: int | None = None,
) -> ExpiryBySupplier:
    """Read the expiring stock and add it up per supplier."""
    found = expiry_soon.report(tx, as_of=as_of, within_days=within_days, limit=limit)
    owner: dict[str, str] = {}
    for lot in lot_store.list_lots(tx):
        owner[lot.code] = lot.supplier_id or ""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx)}
    counted: dict[str, tuple[int, int, date]] = {}
    for row in found.rows:
        supplier_id = owner.get(row.lot_code, "")
        code = codes.get(supplier_id, UNKNOWN)
        count, total, soonest = counted.get(code, (0, 0, row.expires_on))
        counted[code] = (count + 1, total + row.quantity.milli, min(soonest, row.expires_on))
    rows = [
        SupplierExpiry(supplier=code, lots=count, quantity=Quantity(total), soonest=soonest)
        for code, (count, total, soonest) in counted.items()
    ]
    rows.sort(key=lambda row: (row.soonest, row.supplier))
    return ExpiryBySupplier(as_of=as_of, within_days=within_days, suppliers=rows)
