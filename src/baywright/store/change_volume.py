"""
How much writing each kind of record takes.

The audit log counts every write the same way, so a week of partner edits and a week of
picking look alike in it. Grouping the rows by what they touched says which part of the
warehouse the writing actually goes into, and how many separate records that writing spread
across: two hundred changes on six partners is a clean-up, and two hundred changes on two
hundred partners is a backlog.

The actors are counted per kind as well, because a kind of record that only one person ever
touches is a kind of record nobody else can maintain.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from baywright.clock import from_text
from baywright.db.connection import Transaction


@dataclass(frozen=True, slots=True)
class EntityVolume:
    """One kind of record: how many changes, across how many records, by how many people."""

    entity: str
    changes: int
    records: int
    actors: int
    last_at: datetime

    @property
    def per_record(self) -> float:
        """How many changes each record took on average."""
        return self.changes / self.records


@dataclass(frozen=True, slots=True)
class VolumeReport:
    """Every kind of record the log has seen, busiest first."""

    rows: int
    entities: list[EntityVolume]

    @property
    def changes(self) -> int:
        """How many changes were read in total."""
        return sum(entry.changes for entry in self.entities)

    @property
    def busiest(self) -> str | None:
        """The kind of record with the most writing on it."""
        if not self.entities:
            return None
        return self.entities[0].entity


def report(tx: Transaction, *, limit: int | None = None) -> VolumeReport:
    """Read the audit log added up by the kind of record it touched."""
    if limit is not None and tx.count("SELECT COUNT(*) FROM audit_log") > limit:
        tx.truncated = True
    rows = tx.query_all(
        "SELECT entity, COUNT(*) AS changes, COUNT(DISTINCT entity_id) AS records, "
        "COUNT(DISTINCT actor) AS actors, MAX(occurred_at) AS last_at "
        "FROM (SELECT entity, entity_id, actor, occurred_at FROM audit_log "
        "ORDER BY occurred_at DESC LIMIT ?) "
        "GROUP BY entity ORDER BY changes DESC, entity",
        (-1 if limit is None else limit,),
    )
    return VolumeReport(
        rows=sum(int(row["changes"]) for row in rows),
        entities=[
            EntityVolume(
                entity=str(row["entity"]),
                changes=int(row["changes"]),
                records=int(row["records"]),
                actors=int(row["actors"]),
                last_at=from_text(str(row["last_at"])),
            )
            for row in rows
        ],
    )
