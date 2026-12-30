"""
Setting or clearing the day a draft delivery is expected.

The expected date is what puts a delivery on the dock plan, and it is set once when the
receipt is written. A supplier who moves a delivery, a note that arrived without a date and
a date typed for the wrong week all had to be fixed by cancelling the receipt and writing it
again, which loses the lines and the note.

The new date is recorded on the draft only: a posted receipt has arrived, so its expected
date plans nothing and is left alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, day_of, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.store import audit, receiving, support, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ExpectedChange:
    """One change to a delivery's expected day: the receipt, the old date and the new one."""

    number: str
    before: str
    after: str


def set_expected(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    receipt_id: str,
    expected_at: datetime | None,
) -> ExpectedChange:
    """Record the day a draft delivery is expected, or clear it."""
    current = receiving.require(tx, receipt_id)
    if current.posted_at is not None:
        raise ConflictError(
            "a posted receipt has arrived; its expected date plans nothing",
            number=current.number,
        )
    offset = warehouse.offset_hours(tx)
    if expected_at is not None and day_of(expected_at, offset_hours=offset) < day_of(
        current.created_at, offset_hours=offset
    ):
        raise ConflictError(
            "a delivery cannot be expected before the receipt was written",
            number=current.number,
            expected_on=day_of(expected_at, offset_hours=offset).isoformat(),
            written_on=day_of(current.created_at, offset_hours=offset).isoformat(),
        )
    support.set_column(
        tx,
        table="receipt",
        identifier=current.id,
        column="expected_at",
        value=None if expected_at is None else to_text(expected_at),
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="receipt.expected",
        entity="receipt",
        entity_id=current.id,
        detail={
            "number": current.number,
            "before": "" if current.expected_at is None else to_text(current.expected_at),
            "after": "" if expected_at is None else to_text(expected_at),
        },
    )
    return ExpectedChange(
        number=current.number,
        before=""
        if current.expected_at is None
        else day_of(current.expected_at, offset_hours=offset).isoformat(),
        after="" if expected_at is None else day_of(expected_at, offset_hours=offset).isoformat(),
    )
