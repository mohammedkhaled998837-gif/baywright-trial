"""The last-credit page: how long each customer has gone without a credit note.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import customer_last_credit

CREDIT_HEADERS = ("CUSTOMER", "LAST CREDITED", "DAYS BEHIND")


@report_group.command("customer-last-credit")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_last_credit_command(app: AppContext, csv_target: str | None) -> int:
    """How long each customer has gone without a credit note."""
    found = app.read(customer_last_credit.by_customer)
    rows = [
        [
            row.customer,
            row.last_credited.isoformat() if row.last_credited is not None else "never",
            str(row.days_behind),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CREDIT_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "last_credited": (
                            row.last_credited.isoformat() if row.last_credited is not None else None
                        ),
                        "days_behind": row.days_behind,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(CREDIT_HEADERS, rows))
    quiet = found[0]
    emit_line(f"{len(found)} customers, {quiet.customer} has gone {quiet.days_behind} days")
    return 0
