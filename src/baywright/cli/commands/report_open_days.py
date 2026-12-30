"""The book-age page: how long the money has been owed.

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
from baywright.store import open_days

AGE_HEADERS = ("BILLS", "OWED", "AGE DAYS", "WORST DAYS")


@report_group.command("open-days")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the book as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--customer",
    "customer",
    default=None,
    help="Only this customer's open money, by partner code.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the row as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def open_days_command(
    app: AppContext, as_of: str | None, customer: str | None, csv_target: str | None
) -> int:
    """The money-weighted age of the open book, and the oldest bill in it."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(open_days.age, as_of=today, customer=customer)
    rows = [[str(found.bills), found.owed.format(), str(found.days), str(found.worst_days)]]
    if csv_target is not None:
        return emit_csv(headers=AGE_HEADERS, rows=rows, target=csv_target, label="book")
    if app.json_output:
        emit_json(
            {
                "as_of": today.isoformat(),
                "bills": found.bills,
                "owed": found.owed.format(),
                "age_days": found.days,
                "worst_days": found.worst_days,
            }
        )
        return 0
    if found.bills == 0:
        emit_line("no bill is open")
        return 0
    emit_line(render_table(AGE_HEADERS, rows))
    emit_line(
        f"{found.bills} bills owe {found.owed.format()}, {found.days} days old on average, "
        f"the oldest {found.worst_days}"
    )
    return 0
