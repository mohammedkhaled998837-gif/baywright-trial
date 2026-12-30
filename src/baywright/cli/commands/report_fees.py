"""The charges page: what was added to bills after they were issued, by customer.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import sum_money
from baywright.store import fees

FEE_HEADERS = ("CUSTOMER", "CHARGES", "TAKEN BACK", "AMOUNT")


@report_group.command("fees")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def fees_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer was charged after issue, the most charged first."""
    found = app.read(fees.by_customer)
    rows = [
        [entry.customer, str(entry.charges), str(entry.reversals), entry.amount.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=FEE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "amount": sum_money([entry.amount for entry in found]).format(),
                "customers": [
                    {
                        "customer": entry.customer,
                        "charges": entry.charges,
                        "reversals": entry.reversals,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing has been charged after issue")
        return 0
    emit_line(render_table(FEE_HEADERS, rows))
    emit_line(
        f"{len(found)} customers, {sum_money([entry.amount for entry in found]).format()} "
        "added after issue"
    )
    return 0
