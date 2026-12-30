"""
Documents whose details were corrected after they were written.

A receipt written against the wrong supplier, an order taken for the wrong customer, a day
typed a week out: each correction is one audit row, and on its own it says nothing. Read
together they say something worth knowing - which documents had to be put right, and whether
any of them has already been posted or shipped since, because a correction after that point
is a conversation rather than a fix.

Only the correcting actions count. Creating a document, posting it and cancelling it are not
corrections, so they are left out; a document that was never touched does not appear at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction

MAX_ROWS: Final[int] = 500

CORRECTIONS: Final[tuple[str, ...]] = (
    "receipt.supplier",
    "receipt.expected",
    "receipt.note",
    "order.customer",
    "order.requested",
    "order.note",
)

KINDS: Final[dict[str, str]] = {"receipt": "receipt", "order": "order"}


@dataclass(frozen=True, slots=True)
class CorrectedDocument:
    """One document and the corrections recorded against it."""

    number: str
    kind: str
    status: str
    changes: int
    last_action: str
    last_at: datetime
    actors: list[str]

    @property
    def settled(self) -> bool:
        """Whether the document has moved past the point a correction is free."""
        return self.status != "draft"


@dataclass(frozen=True, slots=True)
class CorrectionReport:
    """Every corrected document, most recently corrected first."""

    rows: int
    documents: list[CorrectedDocument]

    @property
    def corrections(self) -> int:
        """How many corrections were recorded in total."""
        return sum(document.changes for document in self.documents)

    @property
    def settled(self) -> int:
        """How many corrected documents have already moved on."""
        return sum(1 for document in self.documents if document.settled)

    @property
    def last_at(self) -> datetime | None:
        """When the newest correction happened."""
        if not self.documents:
            return None
        return self.documents[0].last_at


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> CorrectionReport:
    """Read the corrections recorded against receipts and orders."""
    placeholders = ", ".join("?" for _ in CORRECTIONS)
    statement = f"""
        SELECT a.entity_id AS entity_id,
               a.action AS action,
               a.occurred_at AS occurred_at,
               a.actor AS actor,
               COALESCE(r.number, o.number) AS number,
               COALESCE(r.status, o.status) AS status
        FROM audit_log a
        LEFT JOIN receipt r ON a.entity = 'receipt' AND r.id = a.entity_id
        LEFT JOIN outbound_order o ON a.entity = 'order' AND o.id = a.entity_id
        WHERE a.action IN ({placeholders})
        ORDER BY a.occurred_at DESC, a.id DESC
        LIMIT ?
    """  # noqa: S608 - the placeholders are generated, the values are bound
    rows = tx.query_all(statement, (*CORRECTIONS, limit))

    seen: dict[str, CorrectedDocument] = {}
    order: list[str] = []
    for row in rows:
        entity_id = str(row["entity_id"])
        kind = KINDS.get(str(row["action"]).split(".", 1)[0], "document")
        occurred_at = from_text(str(row["occurred_at"]))
        actor = str(row["actor"])
        found = seen.get(entity_id)
        if found is None:
            seen[entity_id] = CorrectedDocument(
                number=str(row["number"] or entity_id),
                kind=kind,
                status=str(row["status"] or "gone"),
                changes=1,
                last_action=str(row["action"]),
                last_at=occurred_at,
                actors=[actor],
            )
            order.append(entity_id)
            continue
        if actor not in found.actors:
            found.actors.append(actor)
        seen[entity_id] = CorrectedDocument(
            number=found.number,
            kind=found.kind,
            status=found.status,
            changes=found.changes + 1,
            last_action=found.last_action,
            last_at=found.last_at,
            actors=found.actors,
        )
    return CorrectionReport(
        rows=len(rows),
        documents=[seen[entity_id] for entity_id in order],
    )
