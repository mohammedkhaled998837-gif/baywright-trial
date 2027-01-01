"""What is going off, and how much of it there is.

The ledger already carries the lot's expiry date on every on-hand row, so this is
one read rather than a second record of dates. A row is stock that is still in the
warehouse and whose lot expires inside the window asked for - including lots that
have already expired, which are the ones an operator most needs to see.

Stock with no lot, or a lot with no expiry, is not in this report: there is no
date to act on, and inventing one would put a number on the page that nobody can
check. A lot on hold or rejected is reported too, with its status beside it: that
stock is still in the building and still going off, and hiding it would leave the
operator deciding what to do with stock they cannot see.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from baywright.clock import expiry_day, from_text
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import support, warehouse


@dataclass(frozen=True, slots=True)
class ExpiringStock:
    """One on-hand row whose lot expires inside the window."""

    item_id: str
    item_sku: str
    lot_id: str | None
    lot_code: str | None
    location_id: str | None
    location_code: str | None
    quantity: Quantity
    expires_at: datetime
    days_left: int
    lot_status: LotStatus | None = None

    @property
    def is_expired(self) -> bool:
        """Whether the date has already passed."""
        return self.days_left < 0


def _to_row(row: sqlite3.Row, today: date, offset: int) -> ExpiringStock:
    expires_at = from_text(str(row["expires_at"]))
    return ExpiringStock(
        item_id=str(row["item_id"]),
        item_sku=str(row["item_sku"]),
        lot_id=support.text_or_none(row["lot_id"]),
        lot_code=support.text_or_none(row["lot_code"]),
        location_id=support.text_or_none(row["location_id"]),
        location_code=support.text_or_none(row["location_code"]),
        quantity=Quantity(int(row["quantity_milli"])),
        expires_at=expires_at,
        days_left=(expiry_day(expires_at, offset_hours=offset) - today).days,
        lot_status=None if row["lot_status"] is None else LotStatus(str(row["lot_status"])),
    )


def expiring(
    tx: Transaction,
    *,
    now: datetime,
    days: int = 30,
    item_id: str | None = None,
    location_id: str | None = None,
    limit: int | None = None,
) -> list[ExpiringStock]:
    """Stock whose lot expires within ``days`` days of ``now``, soonest first."""
    support.check_page_size(limit)
    offset = warehouse.offset_hours(tx)
    today = warehouse.calendar_day(tx, now)
    horizon = (today + timedelta(days=days)).isoformat()
    rows = tx.query_page(
        "SELECT held.item_id AS item_id, item.sku AS item_sku, held.lot_id AS lot_id, "
        "lot.code AS lot_code, held.location_id AS location_id, "
        "location.code AS location_code, held.quantity_milli AS quantity_milli, "
        "held.expires_at AS expires_at, held.lot_status AS lot_status "
        "FROM stock_on_hand held JOIN item ON item.id = held.item_id "
        "LEFT JOIN lot ON lot.id = held.lot_id "
        "LEFT JOIN location ON location.id = held.location_id "
        "WHERE held.expires_at IS NOT NULL AND substr(held.expires_at,1,10) <= ? "
        "AND (? IS NULL OR held.item_id = ?) "
        "AND (? IS NULL OR held.location_id = ?) "
        "ORDER BY held.expires_at, item.sku, lot.code LIMIT ?",
        (
            horizon,
            item_id,
            item_id,
            location_id,
            location_id,
        ),
        limit=limit,
    )
    return [_to_row(row, today, offset) for row in rows]


def total_of(rows: list[ExpiringStock]) -> Quantity:
    """How much stock the report covers, in one number."""
    return Quantity(sum(entry.quantity.milli for entry in rows))


def expired_count(rows: list[ExpiringStock]) -> int:
    """How many of the reported rows are already past their date."""
    return len([entry for entry in rows if entry.is_expired])
