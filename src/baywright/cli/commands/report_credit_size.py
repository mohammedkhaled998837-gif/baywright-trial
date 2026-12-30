"""The credit-size page: how big the corrections are.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_size

SIZE_HEADERS = ("CUSTOMER", "NOTES", "CREDITED", "AVERAGE")


@report_group.command("credit-size")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_size_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's credit notes are worth, the largest average first."""
    found = app.read(credit_size.by_customer)
    rows = [
        [entry.customer, str(entry.notes), entry.amount.format(), entry.average.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SIZE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "notes": entry.notes,
                        "credited": entry.amount.format(),
                        "average": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no credit note has been given")
        return 0
    emit_line(render_table(SIZE_HEADERS, rows))
    biggest = found[0]
    emit_line(
        f"{len(found)} customers, the largest note is {biggest.customer} at "
        f"{biggest.average.format()}"
    )
    return 0
