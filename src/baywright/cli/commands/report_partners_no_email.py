"""The unreachable-customers page: customers with no email address.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_no_email

EMPTY_HEADERS = ("CODE", "NAME")


@report_group.command("partners-no-email")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_no_email_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with no email, so a bill or a reminder can only be posted or phoned."""
    found = app.read(partners_no_email.customers)
    rows = [[row.code, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [{"code": row.code, "name": row.name} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every customer has an email address")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} customers have no email address")
    return 0
