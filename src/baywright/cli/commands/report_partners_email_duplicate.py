"""The shared-address page: one inbox answering for two partners.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_email_duplicate

EMPTY_HEADERS = ("ADDRESS", "CODES")


@report_group.command("partners-email-duplicate")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_email_duplicate_command(app: AppContext, csv_target: str | None) -> int:
    """Addresses two or more partners answer at, which is one inbox for two accounts."""
    found = app.read(partners_email_duplicate.shared_addresses)
    rows = [[row.address, ", ".join(row.codes)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="addresses")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "addresses": [{"address": row.address, "codes": list(row.codes)} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every partner has its own email address")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} addresses are shared by more than one partner")
    return 0
