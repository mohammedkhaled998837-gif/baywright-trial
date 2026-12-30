"""
The coverage page: how many partners can be rung.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import phone_coverage

HEADERS = ("SIDE", "PARTNERS", "WITH NUMBER", "WITHOUT", "SHARE")


@report_group.command("phone-coverage")
@click.pass_obj
def phone_coverage_command(app: AppContext) -> int:
    """How many live partners carry a telephone number, suppliers and customers apart."""
    found = app.read(phone_coverage.report)
    if app.json_output:
        emit_json(
            {
                "partners": found.partners,
                "with_number": found.with_number,
                "sides": [
                    {
                        "side": side.side,
                        "partners": side.partners,
                        "with_number": side.with_number,
                        "without": side.without,
                        "share": round(side.share, 4),
                    }
                    for side in found.sides
                ],
            }
        )
        return 0
    rows = [
        [
            side.side,
            str(side.partners),
            str(side.with_number),
            str(side.without),
            f"{side.share:.0%}",
        ]
        for side in found.sides
    ]
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{found.with_number} of {found.partners} live partners can be rung")
    return 0
