"""
Copying a receipt into a new draft.

A supplier's delivery note repeats: the same items, the same lots, the same quantities, week
after week. Writing it again line by line is where a lot code gets mistyped, and a mistyped
lot is a pallet nobody can trace later.

A copy takes the supplier and the lines of one receipt into a new draft with a number of its
own, lot codes and dates included. It copies what was expected, not what arrived: the new
receipt is a draft with no posting and no movements.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.spec.receipt import ReceiptSpec
from baywright.store import items, receiving, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CopiedReceipt:
    """A draft copied from another receipt: its number, the source and how many lines came over."""

    number: str
    source: str
    lines: int


def copy(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    source_number: str,
    number: str,
    expected_at: datetime | None = None,
) -> CopiedReceipt:
    """Copy one receipt's supplier and lines into a new draft."""
    support.check_page_size(MAX_ROWS)
    source = receiving.require_by_number(tx, source_number)
    spec = ReceiptSpec(
        number=number, supplier_id=source.supplier_id, expected_at=expected_at, note=source.note
    )
    created = receiving.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    copied = 0
    for line in receiving.lines_of(tx, header_id=source.id):
        receiving.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            receipt_id=created.id,
            item_sku=skus[line.item_id],
            quantity_milli=line.quantity.milli,
            lot_code=line.lot_code,
            expires_at=line.expires_at,
        )
        copied += 1
    return CopiedReceipt(number=created.number, source=source.number, lines=copied)
