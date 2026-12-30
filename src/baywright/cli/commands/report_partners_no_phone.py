"""
The no-number page: partners nobody can ring.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import partners_no_phone

HEADERS = ("SIDE", "CODE", "NAME")


@report_group.command("partners-no-phone")
@click.pass_obj
def partners_no_phone_command(app: AppContext) -> int:
    """Every live supplier and customer with no telephone number recorded."""
    found = app.read(partners_no_phone.partners_without_phone)
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "partners": [
                    {"code": row.code, "name": row.name, "side": row.side} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every live partner has a telephone number")
        return 0
    emit_line(render_table(HEADERS, [[row.side, row.code, row.name] for row in found]))
    suppliers = sum(1 for row in found if row.side == "supplier")
    emit_line(f"{len(found)} partners with no number, {suppliers} of them suppliers")
    return 0
