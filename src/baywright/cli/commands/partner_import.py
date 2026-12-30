"""Setting credit limits, payment terms and late-fee policies from a file.

These are the settings a business agrees away from the system and then has to type in, so
they arrive in a spreadsheet. Each command judges the whole file first and writes nothing
unless ``--record`` is given, and every line it cannot apply is printed with its number so
the person holding the file can find it.

The writing goes through the same store call the single-customer command uses, so a file
can never set something the command could not.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import click

from baywright.cli.commands.partners import partner_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.store import partner_files
from baywright.store import partners as partner_store

IMPORT_HEADERS = ("LINE", "CODE", "SETTING", "PROBLEM")


def _cells(row: partner_files.SettingRow) -> list[str]:
    setting = ""
    if row.amount is not None:
        setting = row.amount.format()
    elif row.rate_basis_points is not None:
        setting = f"{row.rate_basis_points / 100:.2f}%"
    elif row.days is not None:
        setting = f"{row.days} days"
    if row.grace_days is not None and row.rate_basis_points is not None:
        setting += f", {row.grace_days} days grace"
    return [str(row.line), row.code, setting, row.problem or ""]


def _dict(row: partner_files.SettingRow) -> dict[str, object]:
    return {
        "line": row.line,
        "code": row.code,
        "limit": None if row.amount is None else row.amount.format(),
        "rate": None if row.rate_basis_points is None else row.rate_basis_points / 100,
        "days": row.days,
        "grace_days": row.grace_days,
        "problem": row.problem,
    }


def _finish(
    app: AppContext, rows: Sequence[partner_files.SettingRow], written: int, label: str
) -> int:
    problems = sum(1 for row in rows if not row.payable)
    if app.json_output:
        emit_json(
            {
                "rows": [_dict(row) for row in rows],
                "applied": written,
                "problems": problems,
            }
        )
        return 0 if problems == 0 else 1
    emit_line(
        f"{len(rows) - problems} of {len(rows)} lines of {label} can be applied, {written} written"
    )
    for row in rows:
        emit_line("  " + "  ".join(cell for cell in _cells(row) if cell))
    if written == 0 and problems == 0:
        emit_line("nothing was written; run again with --record to apply these")
    return 0 if problems == 0 else 1


def _write_limit(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    row: partner_files.SettingRow,
) -> partner_store.Partner:
    return partner_store.set_credit_limit(
        tx, ids=ids, clock=clock, actor=actor, partner_id=partner_id, limit=row.amount
    )


def _write_terms(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    row: partner_files.SettingRow,
) -> partner_store.Partner:
    return partner_store.set_terms(
        tx, ids=ids, clock=clock, actor=actor, partner_id=partner_id, days=row.days or 0
    )


def _write_policy(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    partner_id: str,
    row: partner_files.SettingRow,
) -> partner_store.Partner:
    return partner_store.set_late_fee(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        partner_id=partner_id,
        rate_basis_points=row.rate_basis_points,
        grace_days=row.grace_days,
    )


@partner_group.command("import-limits")
@click.option(
    "--file",
    "file_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Credit limits as CSV: code,limit (a blank limit clears it).",
)
@click.option(
    "--record", "record", is_flag=True, help="Write the limits instead of only showing them."
)
@click.pass_obj
def import_limits(app: AppContext, file_path: Path, record: bool) -> int:
    """Set customer credit limits from a file, judging every line first."""
    database = app.require_database()
    rows = partner_files.plan_limits(database.read(), text=file_path.read_text(encoding="utf-8"))
    written = app.write(partner_files.apply, rows=rows, writer=_write_limit) if record else 0
    return _finish(app, rows, written, "credit limits")


@partner_group.command("import-terms")
@click.option(
    "--file",
    "file_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Payment terms as CSV: code,days.",
)
@click.option(
    "--record", "record", is_flag=True, help="Write the terms instead of only showing them."
)
@click.pass_obj
def import_terms(app: AppContext, file_path: Path, record: bool) -> int:
    """Set customer payment terms from a file, judging every line first."""
    database = app.require_database()
    rows = partner_files.plan_terms(database.read(), text=file_path.read_text(encoding="utf-8"))
    written = app.write(partner_files.apply, rows=rows, writer=_write_terms) if record else 0
    return _finish(app, rows, written, "payment terms")


@partner_group.command("import-policies")
@click.option(
    "--file",
    "file_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Late-fee policies as CSV: code,rate,grace (a blank rate clears it).",
)
@click.option(
    "--record", "record", is_flag=True, help="Write the policies instead of only showing them."
)
@click.pass_obj
def import_policies(app: AppContext, file_path: Path, record: bool) -> int:
    """Set customer late-fee policies from a file, judging every line first."""
    database = app.require_database()
    rows = partner_files.plan_policies(database.read(), text=file_path.read_text(encoding="utf-8"))
    written = app.write(partner_files.apply, rows=rows, writer=_write_policy) if record else 0
    return _finish(app, rows, written, "late-fee policies")
