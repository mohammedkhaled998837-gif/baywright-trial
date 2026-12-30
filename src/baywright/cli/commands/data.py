"""Commands that move records to and from a file.

``bay export`` writes one kind of record as CSV, to stdout or to a path.
``bay import`` reads the same shape back, validates the whole file first, and
writes nothing unless every row is good - so a failed import leaves the warehouse
exactly as it was and the report names every line to fix.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import EXIT_NEGATIVE
from baywright.ids import IdFactory
from baywright.iofiles import write_text
from baywright.transfer import EXPORT_COLUMNS, IMPORT_KINDS, ImportResult, export_rows, import_text


@click.command("export")
@click.argument("kind", type=click.Choice(sorted(EXPORT_COLUMNS)))
@click.option(
    "--out",
    "out_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Write the file here. Default: stdout.",
)
@click.pass_obj
def export_command(app: AppContext, kind: str, out_path: Path | None) -> int:
    """Write one kind of record as CSV."""
    document = export_rows(app.require_database().read(), kind)
    rows = max(0, len(document.splitlines()) - 1)
    if out_path is not None:
        write_text(out_path, document)
    if app.json_output:
        emit_json({"kind": kind, "rows": rows, "path": None if out_path is None else str(out_path)})
        return 0
    if out_path is None:
        click.echo(document, nl=False)
    else:
        emit_line(f"exported {rows} {kind} to {out_path}")
    return 0


def _import(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    kind: str,
    text: str,
    source: str,
    apply: bool,
) -> ImportResult:
    """Validate the file and, when it is clean, create every record in it."""
    return import_text(
        tx, ids=ids, clock=clock, actor=actor, kind=kind, text=text, source=source, apply=apply
    )


@click.command("import")
@click.argument("kind", type=click.Choice(sorted(IMPORT_KINDS)))
@click.option(
    "--from",
    "source_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="CSV file to read.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Validate the file and report problems without writing anything.",
)
@click.pass_obj
def import_command(app: AppContext, kind: str, source_path: Path, dry_run: bool) -> int:
    """Create records from a CSV file, or report every row that stops it."""
    text = source_path.read_text(encoding="utf-8")
    result = app.write(_import, kind=kind, text=text, source=str(source_path), apply=not dry_run)
    if app.json_output:
        emit_json(
            {
                "kind": result.kind,
                "validated": result.validated,
                "imported": result.imported,
                "applied": not dry_run and result.accepted,
                "problems": [
                    {"line": problem.line, "field": problem.field, "problem": problem.problem}
                    for problem in result.problems
                ],
                "count": len(result.problems),
            }
        )
        return 0 if result.accepted else EXIT_NEGATIVE
    if not result.accepted:
        emit_line(
            render_table(
                ("LINE", "FIELD", "PROBLEM"),
                [
                    [str(problem.line), problem.field, problem.problem]
                    for problem in result.problems
                ],
            )
        )
        emit_line(f"{len(result.problems)} problems, nothing imported")
        return EXIT_NEGATIVE
    count = result.validated if dry_run else result.imported
    verb = "would import" if dry_run else "imported"
    emit_line(f"{verb} {count} {kind}")
    return 0
