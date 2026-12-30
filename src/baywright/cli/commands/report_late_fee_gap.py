"""The late-fee-gap page: what the late-fee policy earned and never reached a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import late_fee_gap

GAP_HEADERS = ("INVOICE", "CUSTOMER", "DAYS LATE", "QUOTED", "CHARGED", "GAP")


@report_group.command("late-fee-gap")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Judge lateness as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def late_fee_gap_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What the late-fee policy has earned on each bill and what the bill asks for."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(late_fee_gap.gaps, as_of=today)
    rows = [
        [
            entry.invoice,
            entry.customer,
            str(entry.days_late),
            entry.quoted.format(),
            entry.charged.format(),
            entry.gap.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=GAP_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "gap": app.read(late_fee_gap.total, as_of=today).format(),
                "bills": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "days_late": entry.days_late,
                        "quoted": entry.quoted.format(),
                        "charged": entry.charged.format(),
                        "gap": entry.gap.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no late fee is owed and uncharged")
        return 0
    emit_line(render_table(GAP_HEADERS, rows))
    gap = sum(entry.gap.cents for entry in found)
    emit_line(f"{len(found)} bills, {_money(gap)} earned and not on a bill")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
