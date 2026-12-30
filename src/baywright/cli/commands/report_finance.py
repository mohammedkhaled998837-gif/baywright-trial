"""The money reports that read the ledger as a whole: what was billed and what is owed.

The aging, cash, dso, forecast and overdue reports live in their own modules
(:mod:`baywright.cli.commands.report_aging`, ``report_cashflow`` and ``report_overdue``)
because this file grew past a page; the group object is imported from the report module
rather than declared again, so the help still reads as one list.

Every figure comes from the store module that owns it.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import Money
from baywright.store import balances, revenue

REVENUE_HEADERS = ("MONTH", "INVOICES", "INVOICED", "PAID", "CREDITED", "WRITTEN OFF", "OPEN")
BALANCE_HEADERS = ("CUSTOMER", "INVOICES", "INVOICED", "PAID", "CREDITED", "WRITTEN OFF", "OPEN")


@report_group.command("revenue")
@click.option(
    "--since",
    "since",
    default=None,
    help="First month to report, as YYYY-MM. Default: every month with an invoice.",
)
@click.option("--customer", default=None, help="Only this partner's invoices.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def revenue_command(
    app: AppContext, since: str | None, customer: str | None, csv_target: str | None
) -> int:
    """Report what was billed in each month and how much of it has come in."""
    start = None if since is None else day_from_text(f"{since}-01", field="since")
    database = app.require_database()
    months = revenue.monthly(database.read(), since=start, customer=customer)
    if csv_target is not None:
        return emit_csv(
            headers=REVENUE_HEADERS,
            rows=[
                [
                    month.month,
                    str(month.invoices),
                    month.invoiced.format(),
                    month.paid.format(),
                    month.credited.format(),
                    month.written_off.format(),
                    month.open.format(),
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
                        "invoices": month.invoices,
                        "invoiced": month.invoiced.format(),
                        "paid": month.paid.format(),
                        "credited": month.credited.format(),
                        "written_off": month.written_off.format(),
                        "open": month.open.format(),
                        "currency": month.currency,
                    }
                    for month in months
                ],
                "count": len(months),
                "customer": customer,
            }
        )
        return 0
    if not months:
        emit_line("no invoices have been issued")
        return 0
    rows = [
        [
            month.month,
            str(month.invoices),
            month.invoiced.format(),
            month.paid.format(),
            month.credited.format(),
            month.written_off.format(),
            month.open.format(),
        ]
        for month in months
    ]
    emit_line(render_table(REVENUE_HEADERS, rows))
    return 0


@report_group.command("balances")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def balances_command(app: AppContext, csv_target: str | None) -> int:
    """Report what each customer owes, the ones who owe the most first."""
    database = app.require_database()
    found = balances.by_customer(database.read())
    if csv_target is not None:
        return emit_csv(
            headers=BALANCE_HEADERS,
            rows=[
                [
                    entry.customer,
                    str(entry.invoices),
                    entry.invoiced.format(),
                    entry.paid.format(),
                    entry.credited.format(),
                    entry.written_off.format(),
                    entry.open.format(),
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
                        "invoices": entry.invoices,
                        "invoiced": entry.invoiced.format(),
                        "paid": entry.paid.format(),
                        "credited": entry.credited.format(),
                        "written_off": entry.written_off.format(),
                        "open": entry.open.format(),
                        "currency": entry.currency,
                    }
                    for entry in found
                ],
                "count": len(found),
                "open": Money(sum(entry.open.cents for entry in found)).format(),
            }
        )
        return 0
    if not found:
        emit_line("no customer has been invoiced")
        return 0
    rows = [
        [
            entry.customer,
            str(entry.invoices),
            entry.invoiced.format(),
            entry.paid.format(),
            entry.credited.format(),
            entry.written_off.format(),
            entry.open.format(),
        ]
        for entry in found
    ]
    emit_line(render_table(BALANCE_HEADERS, rows))
    emit_line(f"{len(found)} customers, {Money(sum(e.open.cents for e in found)).format()} open")
    return 0
