"""Cycle counts: what the shelf holds, checked against what the ledger says.

Opening a count snapshots the location: one line per item, lot and owner the ledger
reports there, carrying the expected quantity. The counter then records what they
actually found, line by line. Posting turns every difference into one correction
in the stock ledger, which is the only place a quantity lives - so after a count
the sum of the moves is both what the warehouse holds and what was counted.

A line nobody counted is not a line that matched. Posting refuses until every line
carries a counted quantity, because a forgotten line would otherwise post as "no
variance" and certify stock nobody looked at.

The expected quantity is a snapshot taken when the count opened, and the warehouse
keeps moving while somebody walks the aisle. So the correction is the counted
quantity less what the ledger holds at the moment of posting, not less the
snapshot: correcting against a stale expectation would count the movements that
happened in between a second time and leave the shelf at neither number. Lines
whose expectation drifted are reported on the posted count.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.count import CountSpec
from baywright.spec.enums import CountStatus, MoveKind
from baywright.store import audit, partners, putaway, records, stock, support
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store

COUNT_PREFIX: Final[str] = "cnt"
LINE_PREFIX: Final[str] = "cnl"
REFERENCE: Final[str] = "cycle_count"


@dataclass(frozen=True, slots=True)
class CycleCount:
    """A stored count header: one location, one walk."""

    id: str
    number: str
    location_id: str
    status: CountStatus
    posted_at: datetime | None
    note: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class CycleCountLine:
    """One line of a count: what was expected and what was found, if anything yet."""

    id: str
    count_id: str
    line_no: int
    item_id: str
    lot_id: str | None
    expected_milli: int
    counted_milli: int | None
    owner_id: str | None = None

    @property
    def variance_milli(self) -> int | None:
        """What the counter found less what the ledger said, or ``None`` if uncounted."""
        if self.counted_milli is None:
            return None
        return self.counted_milli - self.expected_milli

    @property
    def is_counted(self) -> bool:
        """Whether somebody has recorded a quantity for this line."""
        return self.counted_milli is not None


def _to_count(row: sqlite3.Row) -> CycleCount:
    return CycleCount(
        id=str(row["id"]),
        number=str(row["number"]),
        location_id=str(row["location_id"]),
        status=CountStatus(str(row["status"])),
        posted_at=support.stamp_or_none(row["posted_at"]),
        note=support.text_or_none(row["note"]),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def _to_line(row: sqlite3.Row) -> CycleCountLine:
    return CycleCountLine(
        id=str(row["id"]),
        count_id=str(row["count_id"]),
        line_no=int(row["line_no"]),
        item_id=str(row["item_id"]),
        lot_id=support.text_or_none(row["lot_id"]),
        owner_id=support.text_or_none(row["owner_id"]),
        expected_milli=int(row["expected_milli"]),
        counted_milli=support.integer_or_none(row["counted_milli"]),
    )


_RECORDS = records.CodeStore(
    table="cycle_count", entity="cycle count", mapper=_to_count, code_column="number"
)
_LINES = records.DocumentStore(
    line_table="cycle_count_line",
    parent_column="count_id",
    entity="cycle count line",
    line_mapper=_to_line,
)

require = _RECORDS.require
find_by_number = _RECORDS.find_by_code
require_by_number = _RECORDS.require_by_code
lines_of = _LINES.lines_of


def _balances(tx: Transaction, location_id: str) -> dict[tuple[str, str | None, str | None], int]:
    return {
        (row.item_id, row.lot_id, row.owner_id): row.quantity.milli
        for row in stock.on_hand(tx, location_id=location_id)
    }


def open_count(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: CountSpec
) -> CycleCount:
    """Open a count of one location, snapshotting the stock the ledger reports there."""
    location = location_store.require(tx, spec.location_id)
    count = _RECORDS.create_unique(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        code=spec.number,
        prefix=COUNT_PREFIX,
        values={
            "number": spec.number,
            "location_id": location.id,
            "status": CountStatus.DRAFT.value,
            "posted_at": None,
            "note": spec.note,
        },
        detail={"number": spec.number, "location_code": location.code},
    )
    for (item_id, lot_id, owner_id), expected in _balances(tx, location.id).items():
        if expected <= 0:
            continue
        _LINES.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            header_id=count.id,
            prefix=LINE_PREFIX,
            values={
                "count_id": count.id,
                "item_id": item_id,
                "lot_id": lot_id,
                "expected_milli": expected,
                "owner_id": owner_id,
                "counted_milli": None,
            },
            detail={"count": count.number, "item_id": item_id},
        )
    return require(tx, count.id)


def line_for(
    tx: Transaction,
    *,
    count_id: str,
    item_sku: str,
    lot_code: str | None,
    customer: str | None = None,
) -> CycleCountLine:
    """The line this item and lot occupy on the count, or a typed not-found error."""
    item = item_store.require_by_sku(tx, item_sku)
    lot = (
        None
        if lot_code is None
        else lot_store.find_by_item_and_code(tx, item_id=item.id, code=lot_code)
    )
    if lot_code is not None and lot is None:
        raise NotFoundError("no lot of this item has that code", lot=lot_code, item=item.sku)
    matches = [
        line
        for line in lines_of(tx, count_id)
        if line.item_id == item.id and line.lot_id == (None if lot is None else lot.id)
    ]
    if customer is not None:
        owner_id = None if customer == "unassigned" else partners.require_by_code(tx, customer).id
        matches = [line for line in matches if line.owner_id == owner_id]
    if len(matches) > 1:
        codes = partners.codes_by_id(tx)
        choices = ", ".join(codes.get(line.owner_id or "", "unassigned") for line in matches)
        raise ConflictError(
            f"more than one owner for this count line, specify --customer ({choices})"
        )
    if matches:
        return matches[0]
    raise NotFoundError(
        "that item is not on this count", item=item.sku, count_id=count_id, lot=lot_code
    )


def record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    count_id: str,
    item_sku: str,
    lot_code: str | None,
    counted_milli: int,
    customer: str | None = None,
) -> CycleCountLine:
    """Record what the counter found on one line of a draft count."""
    count = require(tx, count_id)
    if count.status is not CountStatus.DRAFT:
        raise ConflictError(
            "only a draft count takes counted quantities",
            status=count.status.value,
            count_id=count.id,
        )
    line = line_for(tx, count_id=count.id, item_sku=item_sku, lot_code=lot_code, customer=customer)
    support.set_column(
        tx,
        table="cycle_count_line",
        identifier=line.id,
        column="counted_milli",
        value=counted_milli,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="cycle_count.counted",
        entity="cycle_count_line",
        entity_id=line.id,
        detail={
            "count": count.number,
            "line_no": line.line_no,
            "expected": Quantity(line.expected_milli).format(),
            "counted": Quantity(counted_milli).format(),
        },
    )
    return _LINES.require_line(tx, line.id)


def variance_of(lines: list[CycleCountLine]) -> int:
    """The net difference across counted lines against the snapshot, in milli-units."""
    return sum(line.variance_milli or 0 for line in lines)


def _correction_row(tx: Transaction, count_id: str) -> sqlite3.Row:
    """The count and size of the ledger corrections one posted count wrote."""
    row = tx.query_one(
        "SELECT COUNT(*) AS corrections, COALESCE(SUM(quantity_milli), 0) AS variance "
        "FROM stock_move WHERE reference_type = ? AND reference_id = ? AND kind = ?",
        (REFERENCE, count_id, MoveKind.COUNT_CORRECTION.value),
    )
    if row is None:
        raise NotFoundError("no ledger corrections for this count", count_id=count_id)
    return row


def posted_totals(tx: Transaction, count_id: str) -> tuple[int, int]:
    """How many corrections a posted count wrote, and the net quantity they changed."""
    row = _correction_row(tx, count_id)
    return int(row["corrections"]), int(row["variance"])


def post(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, count_id: str) -> CycleCount:
    """Post a draft count, writing one correction per non-zero variance."""
    count = require(tx, count_id)
    if count.status is not CountStatus.DRAFT:
        raise ConflictError(
            "only a draft count can be posted", status=count.status.value, count_id=count.id
        )
    lines = lines_of(tx, count.id)
    if not lines:
        raise ConflictError(
            "this count has no lines: the location held nothing when it was opened",
            count_id=count.id,
        )
    missing = [line.line_no for line in lines if not line.is_counted]
    if missing:
        raise ConflictError(
            "every line has to be counted before the count can post",
            count_id=count.id,
            uncounted=missing,
        )
    current = _balances(tx, count.location_id)
    corrections = 0
    drifted = 0
    # Make room for surpluses with the shortages on this same count first.
    location = location_store.require(tx, count.location_id)

    def difference(line: CycleCountLine) -> int:
        return (line.counted_milli or 0) - current.get(
            (line.item_id, line.lot_id, line.owner_id), 0
        )

    for line in sorted(lines, key=difference):
        here = current.get((line.item_id, line.lot_id, line.owner_id), 0)
        if here != line.expected_milli:
            drifted += 1
        variance = difference(line)
        if variance == 0:
            continue
        if variance > 0 and location.kind.stores_stock:
            putaway.target_for(
                tx,
                item_id=line.item_id,
                lot_id=line.lot_id,
                quantity=Quantity(variance),
                location_id=location.id,
            )
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            request=stock.MoveRequest(
                kind=MoveKind.COUNT_CORRECTION,
                item_id=line.item_id,
                quantity=Quantity(variance),
                reference_type=REFERENCE,
                reference_id=count.id,
                owner_id=line.owner_id,
                lot_id=line.lot_id,
                location_id=count.location_id,
                note=f"count {count.number} line {line.line_no}",
            ),
        )
        corrections += 1
    return _RECORDS.transition(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        record=count,
        status=CountStatus.POSTED,
        action="post",
        extra={"posted_at": to_text(clock.now())},
        detail={
            "number": count.number,
            "lines": len(lines),
            "corrections": corrections,
            "variance": Quantity(variance_of(lines)).format(),
            "moved_since_opened": drifted,
        },
    )


def cancel(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, count_id: str
) -> CycleCount:
    """Cancel a draft count that will not be finished."""
    count = require(tx, count_id)
    if count.status is not CountStatus.DRAFT:
        raise ConflictError(
            "only a draft count can be cancelled", status=count.status.value, count_id=count.id
        )
    return _RECORDS.transition(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        record=count,
        status=CountStatus.CANCELLED,
        action="cancel",
    )


def list_counts(
    tx: Transaction, *, status: CountStatus | None = None, limit: int | None = None
) -> list[CycleCount]:
    """Counts newest first, optionally narrowed to one status."""
    return _RECORDS.page(
        tx,
        filters=[("status", support.enum_value(status))],
        order_by="created_at DESC, number",
        limit=limit,
    )
