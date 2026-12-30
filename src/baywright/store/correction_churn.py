"""
How soon after writing a document its details get corrected.

A detail typed wrong and put right the same day is a slip at the desk. The same detail put
right a week later is a different problem: the paperwork travelled before anyone noticed,
and whatever was done with it in between was done with the wrong supplier, the wrong
customer or the wrong day on it. Counting the gap between writing a document and correcting
it tells the two apart.

The gap is measured in whole days against the document's own creation time, so a correction
at nine the next morning is one day late even if it is only fourteen hours after the
document was written.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.store import warehouse
from baywright.store.corrected_drafts import CORRECTIONS

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ChurnRow:
    """One kind of document, and how late its corrections came."""

    kind: str
    documents: int
    corrections: int
    same_day: int
    later: int

    @property
    def late_share(self) -> float:
        """What fraction of the corrections came after the day the document was written."""
        return self.later / self.corrections


@dataclass(frozen=True, slots=True)
class ChurnReport:
    """The corrections of every document kind, soonest first."""

    rows: int
    kinds: list[ChurnRow]

    @property
    def corrections(self) -> int:
        """How many corrections were read."""
        return sum(row.corrections for row in self.kinds)

    @property
    def latest_kind(self) -> str | None:
        """The kind whose corrections come latest, if any came late at all."""
        late = [row for row in self.kinds if row.later]
        if not late:
            return None
        return max(late, key=lambda row: row.late_share).kind


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ChurnReport:
    """Read how long after writing the corrections on each document kind arrived."""
    placeholders = ", ".join("?" for _ in CORRECTIONS)
    statement = f"""
        SELECT a.entity AS entity,
               a.entity_id AS entity_id,
               a.occurred_at AS occurred_at,
               COALESCE(r.created_at, o.created_at) AS written_at
        FROM audit_log a
        LEFT JOIN receipt r ON a.entity = 'receipt' AND r.id = a.entity_id
        LEFT JOIN outbound_order o ON a.entity = 'order' AND o.id = a.entity_id
        WHERE a.action IN ({placeholders})
        ORDER BY a.occurred_at DESC, a.id DESC
        LIMIT ?
    """  # noqa: S608 - the placeholders are generated, the values are bound
    offset = warehouse.offset_hours(tx)
    rows = tx.query_all(statement, (*CORRECTIONS, limit))

    documents: dict[str, set[str]] = {}
    corrections: dict[str, int] = {}
    same_day: dict[str, int] = {}
    later: dict[str, int] = {}
    for row in rows:
        kind = str(row["entity"])
        documents.setdefault(kind, set()).add(str(row["entity_id"]))
        corrections[kind] = corrections.get(kind, 0) + 1
        written_at = row["written_at"]
        if written_at is None:
            later[kind] = later.get(kind, 0) + 1
            continue
        gap = _days_between(
            from_text(str(written_at)),
            from_text(str(row["occurred_at"])),
            offset=offset,
        )
        if gap <= 0:
            same_day[kind] = same_day.get(kind, 0) + 1
        else:
            later[kind] = later.get(kind, 0) + 1
    return ChurnReport(
        rows=len(rows),
        kinds=[
            ChurnRow(
                kind=kind,
                documents=len(documents[kind]),
                corrections=corrections[kind],
                same_day=same_day.get(kind, 0),
                later=later.get(kind, 0),
            )
            for kind in sorted(corrections)
        ],
    )


def _days_between(written_at: datetime, corrected_at: datetime, *, offset: int) -> int:
    """Whole warehouse days from one instant to another, never negative.

    Both ends are read on the warehouse calendar, so a document written at 22:00 and corrected at
    23:00 the same evening is the same day's work, not one that crossed midnight in UTC.
    """
    written = day_of(written_at, offset_hours=offset)
    corrected = day_of(corrected_at, offset_hours=offset)
    return max((corrected - written).days, 0)
