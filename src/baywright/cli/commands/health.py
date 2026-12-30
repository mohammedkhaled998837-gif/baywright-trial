"""``bay health``: a fast check that the installation can be operated.

Written to be usable from a container healthcheck or a cron watchdog: exit 0 when
everything needed for work is in place, exit 1 when the database is reachable but
degraded, and exit 2 when it cannot be used at all.
"""

from __future__ import annotations

import click

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.db.migrations import applied_versions
from baywright.db.schema import MIGRATIONS
from baywright.errors import EXIT_NEGATIVE, EXIT_OK, EXIT_UNUSABLE, BaywrightError
from baywright.store import warehouse as warehouse_store
from baywright.telemetry import error_log_path, recorded_failures

REQUIRED_VERSION = max(migration.version for migration in MIGRATIONS)


@click.command("health")
@click.pass_obj
def health_command(app: AppContext) -> int:
    """Report whether the database, schema and warehouse record are usable."""
    checks: list[dict[str, object]] = []
    status = EXIT_OK
    path = app.config.database_path
    checks.append(
        {
            "check": "database_file",
            "ok": path.exists(),
            "detail": str(path),
        }
    )
    if not path.exists():
        status = EXIT_UNUSABLE
    else:
        try:
            database = app.require_database()
            version = max(applied_versions(database) or [0])
            schema_ok = version >= REQUIRED_VERSION
            checks.append(
                {
                    "check": "schema_version",
                    "ok": schema_ok,
                    "detail": f"{version} (required {REQUIRED_VERSION})",
                }
            )
            if not schema_ok:
                status = EXIT_NEGATIVE
            writable = database.is_writable()
            checks.append({"check": "writable", "ok": writable, "detail": ""})
            if not writable:
                status = EXIT_UNUSABLE
            warehouse = warehouse_store.get(database.read())
            checks.append(
                {
                    "check": "warehouse",
                    "ok": warehouse is not None,
                    "detail": "" if warehouse is None else f"{warehouse.code} ({warehouse.name})",
                }
            )
            if warehouse is None and status == EXIT_OK:
                status = EXIT_NEGATIVE
        except BaywrightError as error:
            checks.append({"check": "database_open", "ok": False, "detail": error.code})
            status = EXIT_UNUSABLE
    failures = recorded_failures(app.config.data_dir)
    checks.append(
        {
            "check": "error_log",
            "ok": True,
            "detail": f"{failures} recorded failures in {error_log_path(app.config.data_dir)}",
        }
    )
    payload = {
        "status": "ok"
        if status == EXIT_OK
        else "degraded"
        if status == EXIT_NEGATIVE
        else "unusable",
        "exit_status": status,
        "checks": checks,
    }
    if app.json_output:
        emit_json(payload)
    else:
        for check in checks:
            mark = "ok  " if check["ok"] else "FAIL"
            detail = f"  {check['detail']}" if check["detail"] else ""
            emit_line(f"{mark} {check['check']}{detail}")
        emit_line(f"status: {payload['status']}")
    return status
