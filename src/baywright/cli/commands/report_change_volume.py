"""
The change volume page: which kinds of record the writing goes into.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import AUDIT_LIMIT, CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import change_volume

HEADERS = ("ENTITY", "CHANGES", "RECORDS", "ACTORS", "PER RECORD", "LAST")


@report_group.command("change-volume")
@AUDIT_LIMIT
@CSV_OPTION
@click.pass_obj
def change_volume_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How much writing each kind of record takes, and how far it spreads."""
    found = app.read(change_volume.report, limit=limit)
    return emit_report(
        app,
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
        document=lambda: (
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
        ),
        empty=None,
        closing=lambda: f"{found.changes} changes across {len(found.entities)} kinds of record",
    )
