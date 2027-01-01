"""Commands for whole-database backups and the restore that checks one first.

``bay backup`` writes a consistent copy and the manifest beside it.
``bay backup-verify`` checks a copy against that manifest without touching the
warehouse. ``bay restore`` does the same check and only then replaces the
database, keeping the copy it replaced so the change can be undone.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright import backup
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.db.schema import MIGRATIONS
from baywright.errors import EXIT_NEGATIVE

NEWEST_SCHEMA = MIGRATIONS[-1].version


@click.command("backup")
@click.option(
    "--out",
    "out_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Directory for the copy. Default: the configured backup directory.",
)
@click.pass_obj
def backup_command(app: AppContext, out_dir: Path | None) -> int:
    """Write a copy of the database and the manifest that describes it."""
    directory = app.config.backup_dir if out_dir is None else out_dir
    target, manifest = backup.create(
        app.require_database(any_version=True), clock=app.clock, directory=directory
    )
    if app.json_output:
        emit_json({"path": str(target), "manifest": manifest.to_dict()})
        return 0
    emit_line(f"backed up {backup.describe(manifest)} to {target}")
    return 0


@click.command("backup-verify")
@click.argument("backup_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.pass_obj
def backup_verify_command(app: AppContext, backup_path: Path) -> int:
    """Check a backup against its manifest without restoring it."""
    check = backup.verify(backup_path, newest_schema=NEWEST_SCHEMA)
    if app.json_output:
        emit_json(
            {
                "backup": str(backup_path),
                "matches": check.matches,
                "manifest": check.manifest.to_dict(),
                "problems": list(check.problems),
            }
        )
        return 0 if check.matches else EXIT_NEGATIVE
    if check.matches:
        emit_line(f"{backup_path} is intact: {backup.describe(check.manifest)}")
        return 0
    emit_line(render_table(("PROBLEM",), [[problem] for problem in check.problems]))
    return EXIT_NEGATIVE


def _report_restore(
    app: AppContext,
    *,
    check: backup.Verification,
    backup_path: Path,
    target: Path,
    restored: bool,
    replaced: Path | None,
) -> int:
    """Say what the restore did, or what stopped it, in the caller's output shape."""
    if app.json_output:
        emit_json(
            {
                "backup": str(backup_path),
                "target": str(target),
                "matches": check.matches,
                "restored": restored and check.matches,
                "rows": check.manifest.total_rows,
                "replaced": None if replaced is None else str(replaced),
                "problems": list(check.problems),
            }
        )
        return 0 if check.matches else EXIT_NEGATIVE
    if not check.matches:
        emit_line(render_table(("PROBLEM",), [[problem] for problem in check.problems]))
        return EXIT_NEGATIVE
    if not restored:
        emit_line(
            f"would restore {backup.describe(check.manifest)} into {target}; "
            "pass --yes to replace it"
        )
        return 0
    kept = "" if replaced is None else f"; the previous database is at {replaced}"
    emit_line(f"restored {backup.describe(check.manifest)} into {target}{kept}")
    return 0


@click.command("restore")
@click.argument("backup_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--yes",
    is_flag=True,
    default=False,
    help="Replace the database. Without it the command only reports what it would do.",
)
@click.pass_obj
def restore_command(app: AppContext, backup_path: Path, yes: bool) -> int:
    """Replace the database with a verified backup."""
    target = app.config.database_path
    if yes:
        check, replaced = backup.restore(
            backup_path, target=target, newest_schema=NEWEST_SCHEMA, clock=app.clock
        )
    else:
        check, replaced = backup.verify(backup_path, newest_schema=NEWEST_SCHEMA), None
    return _report_restore(
        app,
        check=check,
        backup_path=backup_path,
        target=target,
        restored=yes,
        replaced=replaced,
    )
