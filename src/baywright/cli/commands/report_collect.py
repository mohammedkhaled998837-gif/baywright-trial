"""The report that says whether chasing a debt is worth the letters it costs.

Its own module because the money reports in :mod:`baywright.cli.commands.report_finance`
already fill a page, and the group object is imported from there so the command still
appears under ``bay report`` beside the others.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import collections

COLLECTION_HEADERS = ("INVOICE", "CUSTOMER", "REMINDERS", "DAYS TO PAY")


def collection_row(entry: collections.ChasedInvoice) -> list[str]:
    """One chased bill as a table row."""
    return [entry.number, entry.customer, str(entry.reminders), str(entry.days_to_pay)]


def collection_dict(entry: collections.ChasedInvoice) -> dict[str, object]:
    """One chased bill as a JSON-ready mapping."""
    return {
        "invoice": entry.number,
        "customer": entry.customer,
        "reminders": entry.reminders,
        "days_to_pay": entry.days_to_pay,
    }


@report_group.command("collections")
@click.option("--customer", default=None, help="Only this partner's invoices.")
@click.option(
    "--since",
    "since",
    default=None,
    help="Only bills issued on or after this day, YYYY-MM-DD.",
)
@LIMIT_OPTION
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one per bill.",
)
@click.pass_obj
def collections_command(
    app: AppContext,
    customer: str | None,
    since: str | None,
    limit: int,
    csv_target: str | None,
    by_customer: bool,
) -> int:
    """How many reminders it took, and how long after the first the money arrived."""
    start = None if since is None else day_from_text(since, field="since")
    if by_customer:
        return _by_customer(app, customer, start, csv_target)
    found = app.read(collections.report, customer=customer, since=start)
    shown = app.page(found.chased, limit=limit)
    if csv_target is not None:
        return emit_csv(
            headers=COLLECTION_HEADERS,
            rows=[collection_row(entry) for entry in shown],
            target=csv_target,
            label="chased bills",
        )
    if app.json_output:
        emit_json(
            {
                "paid_in_full": found.paid_in_full,
                "reminded": found.reminded,
                "paid_without_a_reminder": found.paid_without_a_reminder,
                "average_days_after_first": found.average_days_after_first,
                "fastest": found.fastest,
                "slowest": found.slowest,
                "chased": [collection_dict(entry) for entry in shown],
            }
        )
        return 0
    emit_line(
        f"{found.reminded} of {found.paid_in_full} paid bills were chased; "
        f"{found.paid_without_a_reminder} paid with no reminder"
    )
    if found.reminded == 0:
        emit_line("no chased bill has been paid yet, so there is nothing to average")
        return 0
    emit_line(
        f"after the first reminder the money took {found.average_days_after_first} days "
        f"on average, {found.fastest} at the fastest and {found.slowest} at the slowest"
    )
    emit_line(render_table(COLLECTION_HEADERS, [collection_row(entry) for entry in shown]))
    return 0


CHASE_CUSTOMER_HEADERS = ("CUSTOMER", "CHASED", "REMINDERS", "AVERAGE DAYS", "WORST DAYS")


def _by_customer(
    app: AppContext, customer: str | None, since: date | None, csv_target: str | None
) -> int:
    """The chase one customer at a time: how many letters and how long they took."""
    found = app.read(collections.by_customer, customer=customer, since=since)
    rows = [
        [
            entry.customer,
            str(entry.chased),
            str(entry.reminders),
            str(entry.average_days),
            str(entry.worst_days),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(
            headers=CHASE_CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers"
        )
    if app.json_output:
        emit_json(
            {
                "customers": [
                    {
                        "customer": entry.customer,
                        "chased": entry.chased,
                        "reminders": entry.reminders,
                        "average_days": entry.average_days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no chased bill has been paid yet, so there is nothing to average")
        return 0
    emit_line(render_table(CHASE_CUSTOMER_HEADERS, rows))
    return 0
