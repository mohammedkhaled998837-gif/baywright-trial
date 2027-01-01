"""Each supplier's share of lots in a given status."""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import lots, partners


def counts(tx: Transaction, status: LotStatus, *, limit: int | None) -> list[tuple[str, int, int]]:
    """Return supplier, total lots and matching lots, ranked by whole percent."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx)}
    counted: dict[str, tuple[int, int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.supplier_id is None:
            continue
        supplier = codes.get(lot.supplier_id, lot.supplier_id)
        total, matched = counted.get(supplier, (0, 0))
        counted[supplier] = total + 1, matched + int(lot.status is status)
    rows = [(code, total, n) for code, (total, n) in counted.items() if n]
    return sorted(rows, key=lambda row: (-(row[2] * 100 // row[1]), -row[2], row[0]))
