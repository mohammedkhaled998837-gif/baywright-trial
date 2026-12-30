"""The bad-address page: partners whose email cannot be sent to.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_email_invalid

EMPTY_HEADERS = ("CODE", "NAME", "ADDRESS")


@report_group.command("partners-email-invalid")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_email_invalid_command(app: AppContext, csv_target: str | None) -> int:
    """Addresses that cannot be sent to, which bounce hours after the bill was posted."""
    found = app.read(partners_email_invalid.bad_addresses)
    rows = [[row.code, row.name, row.address] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="addresses")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "addresses": [
                    {"code": row.code, "name": row.name, "address": row.address} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every partner address can be sent to")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} partner addresses cannot be sent to")
    return 0
