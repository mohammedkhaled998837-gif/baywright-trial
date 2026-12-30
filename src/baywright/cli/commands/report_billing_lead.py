"""The billing-lag page: how long after a period ends the bill goes out.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import billing_lead

BILL_HEADERS = ("INVOICE", "CUSTOMER", "PERIOD END", "ISSUED", "DAYS")
MONTH_HEADERS = ("MONTH", "BILLS", "AVERAGE DAYS", "WORST DAYS")


@report_group.command("billing-lead")
@click.option(
    "--by-month",
    "by_month",
    is_flag=True,
    help="One line per month billed for instead of one line per bill.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def billing_lead_command(app: AppContext, by_month: bool, csv_target: str | None) -> int:
    """How long each bill waited between the period ending and the bill going out."""
    if by_month:
        return _by_month(app, csv_target)
    found = app.read(billing_lead.bills)
    rows = [
        [
            entry.number,
            entry.customer,
            entry.period_end.isoformat(),
            entry.issued_on.isoformat(),
            str(entry.days),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=BILL_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "invoice": entry.number,
                        "customer": entry.customer,
                        "period_end": entry.period_end.isoformat(),
                        "issued": entry.issued_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(BILL_HEADERS, rows))
    slowest = found[0]
    emit_line(f"{len(found)} bills, the slowest was {slowest.number} at {slowest.days} days")
    return 0


def _by_month(app: AppContext, csv_target: str | None) -> int:
    """The same bills, one line per month billed for."""
    found = app.read(billing_lead.monthly)
    rows = [
        [entry.month, str(entry.bills), str(entry.days), str(entry.worst_days)] for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    emit_line(f"{len(found)} months billed, {sum(entry.bills for entry in found)} bills")
    return 0
