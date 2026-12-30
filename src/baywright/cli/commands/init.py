"""``bay init``: create the database, its schema and the warehouse record."""

from __future__ import annotations

import click

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.store import warehouse as warehouse_store


@click.command("init")
@click.option("--code", default="MAIN", show_default=True, help="Short facility code.")
@click.option("--name", default="Main Warehouse", show_default=True, help="Facility name.")
@click.option(
    "--timezone-offset-hours",
    type=click.IntRange(-12, 14),
    default=None,
    help="Hours east of UTC for calendar-day billing. Defaults to BAY_TIMEZONE_OFFSET_HOURS.",
)
@click.pass_obj
def init_command(app: AppContext, code: str, name: str, timezone_offset_hours: int | None) -> int:
    """Create the data directory, the database and the warehouse record."""
    app.config.ensure_directories()
    database = app.database(create=True)
    applied = apply_migrations(database, clock=app.clock, migrations=MIGRATIONS)
    with database.transaction() as tx:
        existing = warehouse_store.get(tx)
        created = existing is None
        if existing is None:
            warehouse = warehouse_store.create(
                tx,
                ids=app.ids,
                clock=app.clock,
                actor=app.effective_actor,
                code=code,
                name=name,
                timezone_offset_hours=(
                    app.config.timezone_offset_hours
                    if timezone_offset_hours is None
                    else timezone_offset_hours
                ),
            )
        else:
            warehouse = existing
    payload = {
        "database": str(app.config.database_path),
        "warehouse": {
            "id": warehouse.id,
            "code": warehouse.code,
            "name": warehouse.name,
            "timezone_offset_hours": warehouse.timezone_offset_hours,
        },
        "schema_version": max(applied) if applied else max(m.version for m in MIGRATIONS),
        "migrations_applied": applied,
        "warehouse_created": created,
    }
    if app.json_output:
        emit_json(payload)
    else:
        verb = "created" if created else "already present"
        emit_line(f"database:  {app.config.database_path}")
        emit_line(f"warehouse: {warehouse.code} ({warehouse.name}) {verb}")
        emit_line(f"schema:    version {payload['schema_version']}")
        if applied:
            emit_line(f"migrated:  {', '.join(str(v) for v in applied)}")
    return 0
