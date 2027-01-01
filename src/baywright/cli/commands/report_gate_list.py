"""
The gate list: the suppliers the door can ring.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import csv_option
from baywright.cli.render.report import emit_report
from baywright.store import gate_list


@report_group.command("gate-list")
@csv_option("list")
@click.pass_obj
def gate_list_command(app: AppContext, csv_target: str | None) -> int:
    """Every live supplier the gate can ring, by name."""
    found = app.read(gate_list.gate_list)
    return emit_report(
        app,
        headers=("NAME", "CODE", "NUMBER"),
        rows=[[row.name, row.code, row.phone] for row in found],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "count": len(found),
            "suppliers": [
                {"code": row.code, "name": row.name, "phone": row.phone} for row in found
            ],
        },
        empty="no supplier has a number for the gate to ring",
        closing=lambda: f"{len(found)} suppliers the gate can ring",
    )
