"""The credit-use page: how much of each customer's limit is already used.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_use

USE_HEADERS = ("CUSTOMER", "NAME", "LIMIT", "OPEN", "HEADROOM", "USED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("credit-use")
@click.option(
    "--over",
    "over_only",
    is_flag=True,
    help="Only the customers who owe more than their limit allows.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_use_command(app: AppContext, over_only: bool, csv_target: str | None) -> int:
    """Each customer's credit limit against what they already owe."""
    found = app.read(credit_use.over_limit if over_only else credit_use.by_customer)
    rows = [
        [
            entry.customer,
            entry.name,
            entry.limit.format(),
            entry.open.format(),
            entry.headroom.format(),
            _percent(entry.used),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=USE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "limit": entry.limit.format(),
                        "open": entry.open.format(),
                        "headroom": entry.headroom.format(),
                        "used_basis_points": entry.used,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer has a credit limit recorded")
        return 0
    emit_line(render_table(USE_HEADERS, rows))
    fullest = found[0]
    emit_line(
        f"{len(found)} limits, the fullest is {fullest.customer} at {_percent(fullest.used)}%"
    )
    return 0
