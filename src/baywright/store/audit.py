"""The audit trail.

Every mutation writes one row here inside the same transaction as the change, so
a rollback removes both and a commit keeps both. The actor is required and must
not be blank: an unattributed change is refused rather than recorded anonymously.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import Enum
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import InvariantError, JsonValue
from baywright.ids import IdFactory

AUDIT_PREFIX: Final[str] = "aud"


def record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    action: str,
    entity: str,
    entity_id: str,
    detail: Mapping[str, JsonValue] | None = None,
    request_id: str | None = None,
) -> str:
    """Append one audit row and return its identifier."""
    cleaned_actor = actor.strip()
    if not cleaned_actor:
        raise InvariantError(
            "a mutation needs a non-blank actor", entity=entity, entity_id=entity_id
        )
    if not action.strip():
        raise InvariantError("an audit entry needs an action", entity=entity, entity_id=entity_id)
    audit_id = ids.new(AUDIT_PREFIX)
    tx.execute(
        """
        INSERT INTO audit_log
            (id, occurred_at, actor, action, entity, entity_id, detail, request_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            audit_id,
            to_text(clock.now()),
            cleaned_actor,
            action.strip(),
            entity,
            entity_id,
            json.dumps(dict(detail or {}), sort_keys=True),
            request_id,
        ),
    )
    return audit_id


def for_entity(
    tx: Transaction, *, entity: str, entity_id: str, limit: int | None = None
) -> list[dict[str, object]]:
    """The audit history of one record, newest first."""
    rows = tx.query_page(
        """
        SELECT id, occurred_at, actor, action, entity, entity_id, detail, request_id
        FROM audit_log
        WHERE entity = ? AND entity_id = ?
        ORDER BY occurred_at DESC, id DESC
        LIMIT ?
        """,
        (
            entity,
            entity_id,
        ),
        limit=limit,
    )
    return [
        {
            "id": row["id"],
            "occurred_at": row["occurred_at"],
            "actor": row["actor"],
            "action": row["action"],
            "entity": row["entity"],
            "entity_id": row["entity_id"],
            "detail": json.loads(row["detail"]),
            "request_id": row["request_id"],
        }
        for row in rows
    ]


def recent(
    tx: Transaction, *, limit: int | None = None, actor: str | None = None
) -> list[dict[str, object]]:
    """The newest audit entries across the warehouse."""
    if actor is None:
        rows = tx.query_page(
            "SELECT * FROM audit_log ORDER BY occurred_at DESC, id DESC LIMIT ?",
            (),
            limit=limit,
        )
    else:
        rows = tx.query_page(
            "SELECT * FROM audit_log WHERE actor = ? ORDER BY occurred_at DESC, id DESC LIMIT ?",
            (actor,),
            limit=limit,
        )
    return [
        {
            "id": row["id"],
            "occurred_at": row["occurred_at"],
            "actor": row["actor"],
            "action": row["action"],
            "entity": row["entity"],
            "entity_id": row["entity_id"],
            "detail": json.loads(row["detail"]),
            "request_id": row["request_id"],
        }
        for row in rows
    ]


def latest_instant(tx: Transaction) -> str | None:
    """The most recent audit timestamp, used by the health check."""
    row = tx.query_one("SELECT max(occurred_at) AS latest FROM audit_log")
    latest = None if row is None else row["latest"]
    return None if latest is None else from_text(str(latest)).isoformat()


def status_change(before: Enum, after: Enum) -> dict[str, JsonValue]:
    """The audit detail for a status transition, in the shape every store uses."""
    return {"from": before.value, "after": after.value}
