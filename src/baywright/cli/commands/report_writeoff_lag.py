"""The write-off-lag page: how long a bill was chased before it was given up.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import writeoff_lag

WRITE_OFF_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "GIVEN UP", "DAYS", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "WRITE-OFFS", "AVERAGE DAYS", "WORST DAYS", "AMOUNT")


@report_group.command("writeoff-lag")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per write-off.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def writeoff_lag_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days passed between a bill and the warehouse giving up on it."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(writeoff_lag.write_offs)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.issued_on.isoformat(),
            entry.given_up_on.isoformat(),
            str(entry.days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=WRITE_OFF_HEADERS, rows=rows, target=csv_target, label="write-offs")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "write_offs": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "issued": entry.issued_on.isoformat(),
                        "given_up": entry.given_up_on.isoformat(),
                        "days": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been written off yet")
        return 0
    emit_line(render_table(WRITE_OFF_HEADERS, rows))
    longest = found[0]
    emit_line(
        f"{len(found)} write-offs, the longest chase was {longest.invoice} at {longest.days} days"
    )
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same write-offs per customer, the longest average first."""
    found = app.read(writeoff_lag.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.write_offs),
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
                        "write_offs": entry.write_offs,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been written off yet")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    longest = found[0]
    emit_line(
        f"{len(found)} customers written off, the longest {longest.customer} at {longest.days} days"
    )
    return 0
