"""The fee-lag page: how long after a bill the extra charge was discovered.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import fee_lag

FEE_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "CHARGED", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "FEES", "AVERAGE DAYS", "WORST DAYS", "CHARGED")


@report_group.command("fee-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per fee.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def fee_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the extra charge it turned out to need."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(fee_lag.charges)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.issued_on.isoformat(),
            entry.charged_on.isoformat(),
            str(entry.days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=FEE_HEADERS, rows=rows, target=csv_target, label="fees")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "fees": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "issued": entry.issued_on.isoformat(),
                        "charged": entry.charged_on.isoformat(),
                        "days": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no fee has been added after issue")
        return 0
    emit_line(render_table(FEE_HEADERS, rows))
    latest = found[0]
    emit_line(f"{len(found)} fees, the latest found was {latest.invoice} at {latest.days} days")
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same fees per customer, the latest average first."""
    found = app.read(fee_lag.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.fees),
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
                        "fees": entry.fees,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                        "charged": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no fee has been added after issue")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    latest = found[0]
    emit_line(
        f"{len(found)} customers charged late, the latest {latest.customer} at {latest.days} days"
    )
    return 0
