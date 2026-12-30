"""An empty audit log reads as no kinds of record at all."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import change_volume


def test_an_empty_log_has_no_entities(database: Database) -> None:
    found = change_volume.report(database.read())
    assert found.entities == []
    assert found.changes == 0
    assert found.busiest is None
