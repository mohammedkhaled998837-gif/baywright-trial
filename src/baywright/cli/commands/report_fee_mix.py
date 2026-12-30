"""The fee-mix page: what the charges added after issue were for.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import fee_mix

REASON_HEADERS = ("REASON", "FEES", "AMOUNT", "EACH")


@report_group.command("fee-mix")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def fee_mix_command(app: AppContext, csv_target: str | None) -> int:
    """What the fees added after issue were for, the most valuable reason first."""
    found = app.read(fee_mix.by_reason)
    rows = [
        [entry.reason, str(entry.fees), entry.amount.format(), entry.average.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=REASON_HEADERS, rows=rows, target=csv_target, label="reasons")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "billed": app.read(fee_mix.billed).format(),
                "share_basis_points": app.read(fee_mix.share),
                "reasons": [
                    {
                        "reason": entry.reason,
                        "fees": entry.fees,
                        "amount": entry.amount.format(),
                        "each": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no fee has been added after issue")
        return 0
    emit_line(render_table(REASON_HEADERS, rows))
    total = sum(entry.amount.cents for entry in found)
    basis = app.read(fee_mix.share)
    share = f"{basis / 100:.1f}%"
    emit_line(f"{len(found)} reasons, {_money(total)} added ({share} of what was billed)")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
