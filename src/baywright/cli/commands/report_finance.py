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
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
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
@CSV_OPTION
@click.pass_obj
def revenue_command(
    app: AppContext, since: str | None, customer: str | None, csv_target: str | None
) -> int:
    """Report what was billed in each month and how much of it has come in."""
    start = None if since is None else day_from_text(f"{since}-01", field="since")
    database = app.require_database()
    months = revenue.monthly(database.read(), since=start, customer=customer)
    adjusted = any(r.adjustments.cents for r in months)
    held = any(r.held_money.cents for r in months)
    return emit_report(
        app,
        headers=REVENUE_HEADERS
        + (("ADJUSTMENTS",) if adjusted else ())
        + (("HELD",) if held else ()),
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
            + ([month.adjustments.format()] if adjusted else [])
            + ([month.held_money.format()] if held else [])
            for month in months
        ],
        target=csv_target,
        label="months",
        document=lambda: (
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
                        "held_money": month.held_money.format(),
                        "adjustments": month.adjustments.format(),
                        "currency": month.currency,
                    }
                    for month in months
                ],
                "count": len(months),
                "open": Money(sum(m.open.cents for m in months)).format(),
                "held_money": Money(sum(m.held_money.cents for m in months)).format(),
                "customer": customer,
            }
        ),
        empty="no invoices have been issued",
    )


@report_group.command("balances")
@CSV_OPTION
@click.pass_obj
def balances_command(app: AppContext, csv_target: str | None) -> int:
    """Report what each customer owes, the ones who owe the most first."""
    database = app.require_database()
    found = balances.by_customer(database.read())
    adjusted = any(r.adjustments.cents for r in found)
    held = any(r.held_money.cents for r in found)
    return emit_report(
        app,
        headers=BALANCE_HEADERS
        + (("ADJUSTMENTS",) if adjusted else ())
        + (("HELD",) if held else ()),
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
            + ([entry.adjustments.format()] if adjusted else [])
            + ([entry.held_money.format()] if held else [])
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: (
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
                        "held_money": entry.held_money.format(),
                        "adjustments": entry.adjustments.format(),
                        "currency": entry.currency,
                    }
                    for entry in found
                ],
                "count": len(found),
                "open": Money(sum(entry.open.cents for entry in found)).format(),
                "held_money": Money(sum(entry.held_money.cents for entry in found)).format(),
            }
        ),
        empty="no customer has been invoiced",
        closing=lambda: (
            f"{len(found)} customers, {Money(sum(e.open.cents for e in found)).format()} open"
        ),
    )
