"""The credited-bills page: what part of the bills were given a credit.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import credit_bill_share

SHARE_HEADERS = ("BILLS", "CREDITED", "NOTES", "GIVEN BACK", "SHARE %")


@report_group.command("credit-bill-share")
@click.pass_obj
def credit_bill_share_command(app: AppContext) -> int:
    """What part of the bills were given a credit, and how many notes that took."""
    summary = app.read(credit_bill_share.summary)
    share = summary.share_basis_points / 100
    if app.json_output:
        emit_json(
            {
                "bills": summary.bills,
                "credited": summary.credited,
                "notes": summary.notes,
                "given_back": summary.given_back.format(),
                "share_basis_points": summary.share_basis_points,
            }
        )
        return 0
    if summary.bills == 0:
        emit_line("no bill has been issued yet")
        return 0
    row = [
        str(summary.bills),
        str(summary.credited),
        str(summary.notes),
        summary.given_back.format(),
        f"{share:.1f}",
    ]
    emit_line(render_table(SHARE_HEADERS, [row]))
    emit_line(
        f"{summary.credited} of {summary.bills} bills were credited, {share:.1f}% of the book"
    )
    return 0
