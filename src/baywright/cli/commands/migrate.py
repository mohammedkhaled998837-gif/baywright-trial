"""``bay migrate``: bring the database up to this build's schema."""

from __future__ import annotations

import click

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.db.migrations import applied_versions, apply_migrations
from baywright.db.schema import MIGRATIONS


@click.command("migrate")
@click.pass_obj
def migrate_command(app: AppContext) -> int:
    """Apply every migration the database has not seen yet."""
    database = app.require_database(any_version=True)
    before = applied_versions(database)
    applied = apply_migrations(database, clock=app.clock, migrations=MIGRATIONS)
    payload = {
        "database": str(app.config.database_path),
        "before": before[-1] if before else 0,
        "after": max(applied) if applied else (before[-1] if before else 0),
        "applied": applied,
    }
    if app.json_output:
        emit_json(payload)
    else:
        if applied:
            emit_line(f"applied: {', '.join(str(version) for version in applied)}")
        else:
            emit_line("schema is already current")
        emit_line(f"schema version: {payload['after']}")
    return 0
