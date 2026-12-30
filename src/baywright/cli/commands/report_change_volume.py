"""
The change volume page: which kinds of record the writing goes into.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import change_volume

HEADERS = ("ENTITY", "CHANGES", "RECORDS", "ACTORS", "PER RECORD", "LAST")


@report_group.command("change-volume")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=change_volume.MAX_ROWS,
    show_default=True,
    help="How many audit rows to read back.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def change_volume_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How much writing each kind of record takes, and how far it spreads."""
    found = app.read(change_volume.report, limit=limit)
    if csv_target is not None:
        return emit_csv(
            headers=HEADERS,
            rows=[
                [
                    entry.entity,
                    str(entry.changes),
                    str(entry.records),
                    str(entry.actors),
                    f"{entry.per_record:.1f}",
                    entry.last_at.isoformat(),
                ]
                for entry in found.entities
            ],
            target=csv_target,
            label="rows",
        )
    if app.json_output:
        emit_json(
            {
                "rows": found.rows,
                "changes": found.changes,
                "busiest": found.busiest,
                "entities": [
                    {
                        "entity": entry.entity,
                        "changes": entry.changes,
                        "records": entry.records,
                        "actors": entry.actors,
                        "per_record": round(entry.per_record, 2),
                        "last_at": entry.last_at.isoformat(),
                    }
                    for entry in found.entities
                ],
            }
        )
        return 0
    rows = [
        [
            entry.entity,
            str(entry.changes),
            str(entry.records),
            str(entry.actors),
            f"{entry.per_record:.1f}",
            entry.last_at.isoformat(),
        ]
        for entry in found.entities
    ]
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{found.changes} changes across {len(found.entities)} kinds of record")
    return 0
