"""The silence page: when each customer last paid, and what is still owed.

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
from baywright.store import last_payment

SILENCE_HEADERS = ("CUSTOMER", "LAST PAID", "DAYS", "OWED")


def _days(days: int | None) -> str:
    """How the silence reads: a number of days, or that nothing has ever come in."""
    return "never" if days is None else str(days)


@report_group.command("last-payment")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Measure the silence as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def last_payment_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """How long since each customer who owes money last paid anything."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(last_payment.by_customer, as_of=today)
    rows = [
        [
            entry.customer,
            "never" if entry.last_paid is None else entry.last_paid.isoformat(),
            _days(entry.days),
            entry.open.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SILENCE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "customers": [
                    {
                        "customer": entry.customer,
                        "last_paid": (
                            None if entry.last_paid is None else entry.last_paid.isoformat()
                        ),
                        "days": entry.days,
                        "owed": entry.open.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer owes anything")
        return 0
    emit_line(render_table(SILENCE_HEADERS, rows))
    quietest = found[0]
    emit_line(f"{len(found)} customers owe money, the quietest is {quietest.customer}")
    return 0
