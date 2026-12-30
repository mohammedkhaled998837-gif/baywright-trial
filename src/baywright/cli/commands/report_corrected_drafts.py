"""
The corrections page: documents put right after they were written.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import corrected_drafts

HEADERS = ("NUMBER", "KIND", "STATUS", "CHANGES", "LAST", "WHEN")


@report_group.command("corrected-drafts")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=corrected_drafts.MAX_ROWS,
    show_default=True,
    help="How many corrections to read back.",
)
@click.pass_obj
def corrected_drafts_command(app: AppContext, limit: int) -> int:
    """Which documents were corrected after they were written, and whether they had moved on."""
    found = app.read(corrected_drafts.report, limit=limit)
    if app.json_output:
        emit_json(
            {
                "rows": found.rows,
                "corrections": found.corrections,
                "settled": found.settled,
                "last_at": None if found.last_at is None else found.last_at.isoformat(),
                "documents": [
                    {
                        "number": document.number,
                        "kind": document.kind,
                        "status": document.status,
                        "changes": document.changes,
                        "last_action": document.last_action,
                        "last_at": document.last_at.isoformat(),
                        "actors": document.actors,
                    }
                    for document in found.documents
                ],
            }
        )
        return 0
    if not found.documents:
        emit_line("no document has been corrected since the log began")
        return 0
    rows = [
        [
            document.number,
            document.kind,
            document.status,
            str(document.changes),
            document.last_action,
            document.last_at.isoformat(),
        ]
        for document in found.documents
    ]
    emit_line(render_table(HEADERS, rows))
    settled = f", {found.settled} already moved on" if found.settled else ""
    emit_line(f"{found.corrections} corrections on {len(found.documents)} documents{settled}")
    return 0
