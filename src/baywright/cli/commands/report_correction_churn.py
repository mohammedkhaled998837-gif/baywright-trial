"""
The churn page: how soon after writing a document its details get corrected.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import correction_churn

HEADERS = ("KIND", "DOCUMENTS", "CORRECTIONS", "SAME DAY", "LATER", "LATE SHARE")


@report_group.command("correction-churn")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=correction_churn.MAX_ROWS,
    show_default=True,
    help="How many corrections to read back.",
)
@click.pass_obj
def correction_churn_command(app: AppContext, limit: int) -> int:
    """How soon after writing a document its details were corrected."""
    found = app.read(correction_churn.report, limit=limit)
    if app.json_output:
        emit_json(
            {
                "rows": found.rows,
                "corrections": found.corrections,
                "latest_kind": found.latest_kind,
                "kinds": [
                    {
                        "kind": row.kind,
                        "documents": row.documents,
                        "corrections": row.corrections,
                        "same_day": row.same_day,
                        "later": row.later,
                        "late_share": round(row.late_share, 4),
                    }
                    for row in found.kinds
                ],
            }
        )
        return 0
    if not found.kinds:
        emit_line("no document has been corrected since the log began")
        return 0
    rows = [
        [
            row.kind,
            str(row.documents),
            str(row.corrections),
            str(row.same_day),
            str(row.later),
            f"{row.late_share:.0%}",
        ]
        for row in found.kinds
    ]
    emit_line(render_table(HEADERS, rows))
    latest = found.latest_kind
    tail = "" if latest is None else f"; {latest} corrections come latest"
    emit_line(f"{found.corrections} corrections read{tail}")
    return 0
