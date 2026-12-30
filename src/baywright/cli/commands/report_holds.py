"""The holds page: who is stopped, why, and who the book says should be.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.

The suggestions are printed as suggestions. Nothing on this page puts a hold on anybody:
that is a decision about a customer, and it is taken by a person with ``bay partner hold``.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import holds

HELD_HEADERS = ("CUSTOMER", "NAME", "SINCE", "DAYS", "OPEN", "REVIEW", "REASON")
SUGGESTED_HEADERS = ("CUSTOMER", "NAME", "OPEN", "LIMIT", "OVER", "QUIET DAYS")


@report_group.command("holds")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the holds by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--quiet-days",
    "quiet_days",
    type=int,
    default=holds.DEFAULT_QUIET_DAYS,
    show_default=True,
    help="How long a customer over their limit must have sent nothing to be suggested.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the holds as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def holds_command(
    app: AppContext, as_of: str | None, quiet_days: int, csv_target: str | None
) -> int:
    """The customers somebody stopped, and the ones the book is asking about."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(holds.report, as_of=day, quiet_days=quiet_days)
    rows = [
        [
            entry.customer,
            entry.name,
            entry.since.isoformat(),
            str(entry.days),
            entry.open.format(),
            "" if entry.review_on is None else entry.review_on.isoformat(),
            entry.reason,
        ]
        for entry in found.entries
    ]
    if csv_target is not None:
        return emit_csv(headers=HELD_HEADERS, rows=rows, target=csv_target, label="holds")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "held_customers": len(found.entries),
                "held_money": found.money.format(),
                "review_due": found.review_due,
                "quiet_days": found.quiet_days,
                "held": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "since": entry.since.isoformat(),
                        "days": entry.days,
                        "open": entry.open.format(),
                        "reason": entry.reason,
                        "review_on": (
                            None if entry.review_on is None else entry.review_on.isoformat()
                        ),
                        "review_due": entry.review_due,
                    }
                    for entry in found.entries
                ],
                "suggested": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "open": entry.open.format(),
                        "limit": entry.limit.format(),
                        "over": entry.over.format(),
                        "days_since_payment": entry.days_since_payment,
                    }
                    for entry in found.suggested
                ],
            }
        )
        return 0
    if not found.entries:
        emit_line(f"nobody is on hold as of {found.as_of.isoformat()}")
    else:
        emit_line(render_table(HELD_HEADERS, rows))
        emit_line(f"{len(found.entries)} on hold holding {found.money.format()}")
        if found.review_due:
            emit_line(f"{found.review_due} of those are due for a review")
    if not found.suggested:
        return 0
    emit_line("")
    emit_line(f"over the limit and quiet for {found.quiet_days} days: worth a decision")
    emit_line(
        render_table(
            SUGGESTED_HEADERS,
            [
                [
                    entry.customer,
                    entry.name,
                    entry.open.format(),
                    entry.limit.format(),
                    entry.over.format(),
                    "never" if entry.days_since_payment is None else str(entry.days_since_payment),
                ]
                for entry in found.suggested
            ],
        )
    )
    return 0
