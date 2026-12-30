"""
The gate list: the suppliers the door can ring.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import gate_list

HEADERS = ("NAME", "CODE", "NUMBER")


@report_group.command("gate-list")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the list as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def gate_list_command(app: AppContext, csv_target: str | None) -> int:
    """Every live supplier the gate can ring, by name."""
    found = app.read(gate_list.gate_list)
    rows = [[row.name, row.code, row.phone] for row in found]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "suppliers": [
                    {"code": row.code, "name": row.name, "phone": row.phone} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no supplier has a number for the gate to ring")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found)} suppliers the gate can ring")
    return 0
