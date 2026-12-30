"""The credit-lag page: how long after a bill went out it had to be corrected.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_lag

CREDIT_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "CREDITED", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "CREDITS", "AVERAGE DAYS", "WORST DAYS", "CREDITED")


@report_group.command("credit-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per credit note.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the credit note that corrected it."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(credit_lag.corrections)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.issued_on.isoformat(),
            entry.credited_on.isoformat(),
            str(entry.days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CREDIT_HEADERS, rows=rows, target=csv_target, label="credits")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "credits": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "issued": entry.issued_on.isoformat(),
                        "credited": entry.credited_on.isoformat(),
                        "days": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been corrected yet")
        return 0
    emit_line(render_table(CREDIT_HEADERS, rows))
    slowest = found[0]
    emit_line(f"{len(found)} corrections, the slowest was {slowest.invoice} at {slowest.days} days")
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same corrections per customer, the slowest average first."""
    found = app.read(credit_lag.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.credits),
            str(entry.days),
            str(entry.worst_days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "credits": entry.credits,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                        "credited": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been corrected yet")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    slowest = found[0]
    emit_line(
        f"{len(found)} customers corrected, the slowest {slowest.customer} at {slowest.days} days"
    )
    return 0
