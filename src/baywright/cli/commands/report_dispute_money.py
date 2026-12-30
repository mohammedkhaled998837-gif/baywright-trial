"""The dispute-money page: what the arguments are holding, by customer.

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
from baywright.store import dispute_money

DISPUTE_HEADERS = ("CUSTOMER", "DISPUTES", "HELD", "OLDEST DAYS")


@report_group.command("dispute-money")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Judge the age of the arguments as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def dispute_money_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What each customer's open arguments are holding back."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(dispute_money.by_customer, as_of=today)
    rows = [
        [entry.customer, str(entry.disputes), entry.money.format(), str(entry.oldest_days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DISPUTE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "share_basis_points": app.read(dispute_money.share, as_of=today),
                "customers": [
                    {
                        "customer": entry.customer,
                        "disputes": entry.disputes,
                        "held": entry.money.format(),
                        "oldest_days": entry.oldest_days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill is under dispute")
        return 0
    emit_line(render_table(DISPUTE_HEADERS, rows))
    held = sum(entry.money.cents for entry in found)
    share = app.read(dispute_money.share, as_of=today)
    emit_line(f"{len(found)} customers hold {_money(held)} ({share / 100:.1f}% of what is owed)")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
