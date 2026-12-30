"""The cash reports: what came in, how fast it came, and what is expected next.

Split out of :mod:`baywright.cli.commands.report_finance` when that module grew past a
page; the group object is imported from the report module so the commands still appear
under ``bay report`` beside the others.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import cash, dso, forecast

CASH_HEADERS = ("MONTH", "RECEIVED", "CREDITED", "WRITTEN OFF", "MOVEMENTS")
CASH_CUSTOMER_HEADERS = ("CUSTOMER", "RECEIVED", "CREDITED", "WRITTEN OFF", "MOVEMENTS")
DSO_HEADERS = ("MONTH", "PAID IN FULL", "AVERAGE DAYS", "WORST")
FORECAST_HEADERS = ("WEEK", "INVOICES", "DUE")
FORECAST_CSV_HEADERS = ("WEEK", "STARTS ON", "INVOICES", "DUE")


@report_group.command("cash")
@click.option("--since", "since", default=None, help="First month to report, as YYYY-MM.")
@click.option("--customer", default=None, help="Only this partner's money.")
@click.option("--by-customer", "by_customer", is_flag=True, help="One line per customer.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def cash_command(
    app: AppContext,
    since: str | None,
    customer: str | None,
    by_customer: bool,
    csv_target: str | None,
) -> int:
    """Report the money that moved each month, dated by when it moved."""
    start = None if since is None else day_from_text(f"{since}-01", field="since")
    database = app.require_database()
    if by_customer:
        return _cash_by_customer(app, database.read(), start, csv_target)
    months = cash.monthly(database.read(), since=start, customer=customer)
    if csv_target is not None:
        return emit_csv(
            headers=CASH_HEADERS,
            rows=[
                [
                    month.month,
                    month.received.format(),
                    month.credited.format(),
                    month.written_off.format(),
                    str(month.movements),
                ]
                for month in months
            ],
            target=csv_target,
            label="months",
        )
    if app.json_output:
        emit_json(
            {
                "months": [
                    {
                        "month": month.month,
                        "received": month.received.format(),
                        "credited": month.credited.format(),
                        "written_off": month.written_off.format(),
                        "movements": month.movements,
                    }
                    for month in months
                ],
                "count": len(months),
                "customer": customer,
                "received": Money(sum(month.received.cents for month in months)).format(),
            }
        )
        return 0
    if not months:
        emit_line("no money has moved")
        return 0
    rows = [
        [
            month.month,
            month.received.format(),
            month.credited.format(),
            month.written_off.format(),
            str(month.movements),
        ]
        for month in months
    ]
    emit_line(render_table(CASH_HEADERS, rows))
    emit_line(
        f"{Money(sum(month.received.cents for month in months)).format()} received "
        f"across {len(months)} months"
    )
    return 0


def _cash_by_customer(
    app: AppContext, tx: Transaction, start: date | None, csv_target: str | None
) -> int:
    """Print the money that moved, one line per customer, the biggest receipt first."""
    found = cash.by_customer(tx, since=start)
    if csv_target is not None:
        return emit_csv(
            headers=CASH_CUSTOMER_HEADERS,
            rows=[
                [
                    entry.customer,
                    entry.received.format(),
                    entry.credited.format(),
                    entry.written_off.format(),
                    str(entry.movements),
                ]
                for entry in found
            ],
            target=csv_target,
            label="customers",
        )
    if app.json_output:
        emit_json(
            {
                "customers": [
                    {
                        "customer": entry.customer,
                        "received": entry.received.format(),
                        "credited": entry.credited.format(),
                        "written_off": entry.written_off.format(),
                        "movements": entry.movements,
                    }
                    for entry in found
                ],
                "count": len(found),
                "received": Money(sum(entry.received.cents for entry in found)).format(),
            }
        )
        return 0
    if not found:
        emit_line("no money has moved")
        return 0
    rows = [
        [
            entry.customer,
            entry.received.format(),
            entry.credited.format(),
            entry.written_off.format(),
            str(entry.movements),
        ]
        for entry in found
    ]
    emit_line(render_table(CASH_CUSTOMER_HEADERS, rows))
    emit_line(
        f"{Money(sum(entry.received.cents for entry in found)).format()} received "
        f"from {len(found)} customers"
    )
    return 0


@report_group.command("dso")
@click.option("--customer", default=None, help="Only this partner's bills.")
@click.option("--by-customer", "by_customer", is_flag=True, help="One line per customer.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def dso_command(
    app: AppContext, customer: str | None, by_customer: bool, csv_target: str | None
) -> int:
    """Report how many days customers take to pay, by month of billing."""
    database = app.require_database()
    if by_customer:
        return _dso_by_customer(app, database.read(), csv_target)
    found = dso.report(database.read(), customer=customer)
    if csv_target is not None:
        return emit_csv(
            headers=DSO_HEADERS,
            rows=[
                [month.month, str(month.paid_in_full), str(month.days), str(month.worst_days)]
                for month in found.months
            ],
            target=csv_target,
            label="months",
        )
    if app.json_output:
        emit_json(
            {
                "customer": customer,
                "paid_in_full": found.paid_in_full,
                "average_days": found.average_days,
                "written_off": found.written_off,
                "credited": found.credited,
                "months": [
                    {
                        "month": month.month,
                        "paid_in_full": month.paid_in_full,
                        "days": month.days,
                        "worst_days": month.worst_days,
                    }
                    for month in found.months
                ],
            }
        )
        return 0
    if not found.months:
        emit_line("no invoice has been paid in full yet")
        return 0
    rows = [
        [month.month, str(month.paid_in_full), str(month.days), str(month.worst_days)]
        for month in found.months
    ]
    emit_line(render_table(DSO_HEADERS, rows))
    emit_line(
        f"{found.paid_in_full} invoices paid in full, {found.average_days} days on average; "
        f"{found.credited} closed by credit, {found.written_off} written off"
    )
    return 0


@report_group.command("forecast")
@click.option("--weeks", type=int, default=4, show_default=True, help="How many weeks ahead.")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day the forecast starts from, YYYY-MM-DD. Default: today.",
)
@click.option("--by-customer", "by_customer", is_flag=True, help="One line per customer.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def forecast_command(
    app: AppContext,
    weeks: int,
    as_of: str | None,
    by_customer: bool,
    csv_target: str | None,
) -> int:
    """Report what is expected to arrive, week by week, from the bills issued."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    database = app.require_database()
    if by_customer:
        return _forecast_by_customer(app, database.read(), day, weeks, csv_target)
    found = forecast.by_week(database.read(), as_of=day, weeks=weeks)
    if csv_target is not None:
        return emit_csv(
            headers=FORECAST_CSV_HEADERS,
            rows=[
                [
                    week.label,
                    "" if week.starts_on is None else week.starts_on.isoformat(),
                    str(week.invoices),
                    week.due.format(),
                ]
                for week in found.weeks
            ],
            target=csv_target,
            label="weeks",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "weeks": [
                    {
                        "label": week.label,
                        "starts_on": None if week.starts_on is None else week.starts_on.isoformat(),
                        "ends_on": None if week.ends_on is None else week.ends_on.isoformat(),
                        "invoices": week.invoices,
                        "due": week.due.format(),
                    }
                    for week in found.weeks
                ],
                "disputed": found.disputed.format(),
                "no_due_date": found.no_due_date.format(),
                "currency": found.currency,
            }
        )
        return 0
    rows = [[week.label, str(week.invoices), week.due.format()] for week in found.weeks]
    emit_line(render_table(FORECAST_HEADERS, rows))
    emit_line(
        f"{Money(sum(week.due.cents for week in found.weeks)).format()} expected in {weeks} weeks; "
        f"{found.disputed.format()} disputed and {found.no_due_date.format()} undated left out"
    )
    return 0


DSO_CUSTOMER_HEADERS = ("CUSTOMER", "PAID IN FULL", "AVERAGE DAYS", "WORST")


def _dso_by_customer(app: AppContext, tx: Transaction, csv_target: str | None) -> int:
    """Days to payment one customer at a time, the slowest first."""
    found = dso.by_customer(tx)
    rows = [
        [entry.customer, str(entry.paid_in_full), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(
            headers=DSO_CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers"
        )
    if app.json_output:
        emit_json(
            {
                "customers": [
                    {
                        "customer": entry.customer,
                        "paid_in_full": entry.paid_in_full,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no bill has been paid in full yet, so there is nothing to average")
        return 0
    emit_line(render_table(DSO_CUSTOMER_HEADERS, rows))
    return 0


FORECAST_CUSTOMER_HEADERS = ("CUSTOMER", "INVOICES", "DUE")


def _forecast_by_customer(
    app: AppContext, tx: Transaction, day: date, weeks: int, csv_target: str | None
) -> int:
    """What each customer is expected to pay inside the window, the biggest first."""
    found = forecast.by_customer(tx, as_of=day, weeks=weeks)
    rows = [[entry.customer, str(entry.invoices), entry.due.format()] for entry in found]
    if csv_target is not None:
        return emit_csv(
            headers=FORECAST_CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers"
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "weeks": weeks,
                "customers": [
                    {
                        "customer": entry.customer,
                        "invoices": entry.invoices,
                        "due": entry.due.format(),
                    }
                    for entry in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("nothing falls due from a customer inside this window")
        return 0
    emit_line(render_table(FORECAST_CUSTOMER_HEADERS, rows))
    return 0
