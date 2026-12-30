"""The unreferenced page: the payments that arrived with nothing to match them to.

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
from baywright.store import payment_reference

PAYMENT_HEADERS = ("INVOICE", "AMOUNT", "PAID", "DAYS")


@report_group.command("payment-reference")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the unreferenced payments as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only the cash that has sat unmatched at least this many days.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_reference_command(
    app: AppContext, as_of: str | None, older_than: int | None, csv_target: str | None
) -> int:
    """The payments that came in without a reference to match them by."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(payment_reference.unreferenced, as_of=today, older_than=older_than)
    rows = [
        [entry.invoice, entry.amount.format(), entry.paid_on.isoformat(), str(entry.days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=PAYMENT_HEADERS, rows=rows, target=csv_target, label="payments")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "share_basis_points": app.read(payment_reference.share, as_of=today),
                "payments": [
                    {
                        "invoice": entry.invoice,
                        "amount": entry.amount.format(),
                        "paid": entry.paid_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every payment carries a reference")
        return 0
    emit_line(render_table(PAYMENT_HEADERS, rows))
    loose = sum(entry.amount.cents for entry in found)
    share = app.read(payment_reference.share, as_of=today)
    emit_line(f"{len(found)} payments worth {_money(loose)} ({share / 100:.1f}% of what came in)")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
