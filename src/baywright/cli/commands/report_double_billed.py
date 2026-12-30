"""The double-billed page: bills that cover the same days for the same customer.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import double_billed

DOUBLE_HEADERS = ("CUSTOMER", "FIRST", "SECOND", "FIRST PERIOD", "SECOND PERIOD", "DAYS", "MONEY")


@report_group.command("double-billed")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def double_billed_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that cover the same days for the same customer, which is money billed twice."""
    found = app.read(double_billed.overlapping)
    rows = [
        [
            row.customer,
            row.first,
            row.second,
            row.first_period,
            row.second_period,
            str(row.overlap_days),
            row.money.format(),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DOUBLE_HEADERS, rows=rows, target=csv_target, label="pairs")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "pairs": [
                    {
                        "customer": row.customer,
                        "first": row.first,
                        "second": row.second,
                        "first_period": row.first_period,
                        "second_period": row.second_period,
                        "overlap_days": row.overlap_days,
                        "money": row.money.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer has been billed twice for the same days")
        return 0
    emit_line(render_table(DOUBLE_HEADERS, rows))
    top = found[0]
    emit_line(
        f"{len(found)} pairs, {top.customer} was billed {top.first} and {top.second} for "
        f"{top.overlap_days} of the same days"
    )
    return 0
