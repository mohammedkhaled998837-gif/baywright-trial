"""The overdue report: the bills past the day they were due, and how far past.

Split out of :mod:`baywright.cli.commands.report_finance` when that module grew past a
page; the group object is imported from the report module so the command still appears
under ``bay report`` beside the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import Money
from baywright.store import overdue

OVERDUE_HEADERS = ("INVOICE", "CUSTOMER", "DUE", "DAYS OVERDUE", "OPEN", "DISPUTED")


@report_group.command("overdue")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge lateness by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--candidates",
    "candidate_days",
    type=int,
    default=None,
    help="Only bills this many days late that have had no payment at all.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def overdue_command(
    app: AppContext, as_of: str | None, candidate_days: int | None, csv_target: str | None
) -> int:
    """Report the bills past the day they were due."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    database = app.require_database()
    if candidate_days is not None:
        found = overdue.write_off_candidates(
            database.read(), as_of=day, older_than_days=candidate_days
        )
    else:
        found = overdue.overdue(database.read(), as_of=day)
    if csv_target is not None:
        return emit_csv(
            headers=OVERDUE_HEADERS,
            rows=[
                [
                    entry.number,
                    entry.customer,
                    entry.due_on.isoformat(),
                    str(entry.days_overdue),
                    entry.open.format(),
                    "yes" if entry.disputed else "",
                ]
                for entry in found
            ],
            target=csv_target,
            label="overdue bills",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "invoices": [
                    {
                        "number": entry.number,
                        "customer": entry.customer,
                        "due_on": entry.due_on.isoformat(),
                        "days_overdue": entry.days_overdue,
                        "open": entry.open.format(),
                        "currency": entry.currency,
                        "disputed": entry.disputed,
                    }
                    for entry in found
                ],
                "count": len(found),
                "open": Money(sum(entry.open.cents for entry in found)).format(),
            }
        )
        return 0
    if not found:
        emit_line(
            "no late bill is old enough with nothing paid against it"
            if candidate_days is not None
            else "nothing is past its due date"
        )
        return 0
    rows = [
        [
            entry.number,
            entry.customer,
            entry.due_on.isoformat(),
            str(entry.days_overdue),
            entry.open.format(),
            "yes" if entry.disputed else "",
        ]
        for entry in found
    ]
    emit_line(render_table(OVERDUE_HEADERS, rows))
    emit_line(
        f"{len(found)} bills past due, "
        f"{Money(sum(entry.open.cents for entry in found)).format()} open"
    )
    return 0
