"""The credit-mix page: what the credit notes were for, and which reason costs the most.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_mix

REASON_HEADERS = ("REASON", "NOTES", "AMOUNT", "EACH")


@report_group.command("credit-mix")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_mix_command(app: AppContext, csv_target: str | None) -> int:
    """What the credit notes were given for, the most expensive reason first."""
    found = app.read(credit_mix.by_reason)
    rows = [
        [entry.reason, str(entry.notes), entry.amount.format(), entry.average.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=REASON_HEADERS, rows=rows, target=csv_target, label="reasons")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "credited": app.read(credit_mix.billed).format(),
                "share_basis_points": app.read(credit_mix.share),
                "reasons": [
                    {
                        "reason": entry.reason,
                        "notes": entry.notes,
                        "amount": entry.amount.format(),
                        "each": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no credit note has been given")
        return 0
    emit_line(render_table(REASON_HEADERS, rows))
    total = sum(entry.amount.cents for entry in found)
    basis = app.read(credit_mix.share)
    share = f"{basis / 100:.1f}%"
    emit_line(f"{len(found)} reasons, {_money(total)} credited back ({share} of what was billed)")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
