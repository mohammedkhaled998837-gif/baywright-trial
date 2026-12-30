"""The audit page: what changed lately, by what was done and who did it.

Its own module because the reports in :mod:`baywright.cli.commands.report` already fill a
page; the group object is imported from there so the command sits under ``bay report`` with
the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import audit_summary

ACTION_HEADERS = ("ACTION", "CHANGES", "ACTORS")
ACTOR_HEADERS = ("ACTOR", "CHANGES", "ACTIONS")


@report_group.command("audit-summary")
@click.option("--actor", "actor", default=None, help="Only this actor's changes.")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=audit_summary.MAX_ROWS,
    show_default=True,
    help="How many audit rows to read back.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the actions as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def audit_summary_command(
    app: AppContext, actor: str | None, limit: int, csv_target: str | None
) -> int:
    """What changed lately, added up by action and by actor."""
    found = app.read(audit_summary.report, actor=actor, limit=limit)
    rows = [[entry.action, str(entry.count), ", ".join(entry.actors)] for entry in found.actions]
    if csv_target is not None:
        return emit_csv(headers=ACTION_HEADERS, rows=rows, target=csv_target, label="actions")
    if app.json_output:
        emit_json(
            {
                "rows": found.rows,
                "first": None if found.first is None else found.first.isoformat(),
                "last": None if found.last is None else found.last.isoformat(),
                "actions": [
                    {"action": entry.action, "count": entry.count, "actors": entry.actors}
                    for entry in found.actions
                ],
                "actors": [
                    {"actor": entry.actor, "count": entry.count, "actions": entry.actions}
                    for entry in found.actors
                ],
            }
        )
        return 0
    if found.rows == 0:
        emit_line("nothing has been changed yet")
        return 0
    emit_line(render_table(ACTION_HEADERS, rows))
    emit_line(
        render_table(
            ACTOR_HEADERS,
            [[entry.actor, str(entry.count), str(entry.actions)] for entry in found.actors],
        )
    )
    emit_line(f"{found.rows} changes read")
    return 0
