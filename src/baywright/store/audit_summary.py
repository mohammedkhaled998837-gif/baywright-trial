"""What changed, by what was done and who did it: the audit log added up.

The audit log is a list of single writes, which is what an auditor needs and what nobody can
read: two hundred rows saying a partner was updated is one fact about a busy afternoon. This
counts the rows by the action and by the actor, so the shape of the week is visible - who has
been writing, and what kind of writing it was.

The rows are the record; this is a reading of them. It never rewrites or summarises the detail
field, because the detail is what an audit is for, and it says how many rows it read so nobody
mistakes a page for the whole log.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import audit

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ActionCount:
    """One action, how often it happened, and who did it most."""

    action: str
    count: int
    actors: list[str]


@dataclass(frozen=True, slots=True)
class ActorCount:
    """One actor and how many changes they made."""

    actor: str
    count: int
    actions: int


@dataclass(frozen=True, slots=True)
class AuditSummary:
    """The log added up: by action, by actor, and the window it covers."""

    rows: int
    first: datetime | None
    last: datetime | None
    actions: list[ActionCount]
    actors: list[ActorCount]


def _moment(entry: dict[str, object]) -> datetime:
    """The instant an audit row was written."""
    return from_text(str(entry["occurred_at"]))


def summarise(entries: Iterable[dict[str, object]]) -> AuditSummary:
    """Add a set of audit rows up by action and by actor."""
    actions: dict[str, int] = {}
    action_actors: dict[str, set[str]] = {}
    actors: dict[str, int] = {}
    actor_actions: dict[str, set[str]] = {}
    rows = 0
    first: datetime | None = None
    last: datetime | None = None
    for entry in entries:
        rows += 1
        action = str(entry["action"])
        actor = str(entry["actor"])
        moment = _moment(entry)
        if first is None or moment < first:
            first = moment
        if last is None or moment > last:
            last = moment
        actions[action] = actions.get(action, 0) + 1
        action_actors.setdefault(action, set()).add(actor)
        actors[actor] = actors.get(actor, 0) + 1
        actor_actions.setdefault(actor, set()).add(action)
    return AuditSummary(
        rows=rows,
        first=first,
        last=last,
        actions=sorted(
            [
                ActionCount(
                    action=action,
                    count=count,
                    actors=sorted(action_actors.get(action, set())),
                )
                for action, count in actions.items()
            ],
            key=lambda entry: (-entry.count, entry.action),
        ),
        actors=sorted(
            [
                ActorCount(
                    actor=actor,
                    count=count,
                    actions=len(actor_actions.get(actor, set())),
                )
                for actor, count in actors.items()
            ],
            key=lambda entry: (-entry.count, entry.actor),
        ),
    )


def report(tx: Transaction, *, actor: str | None = None, limit: int = MAX_ROWS) -> AuditSummary:
    """Read the newest audit rows and add them up."""
    return summarise(audit.recent(tx, limit=limit, actor=actor))
