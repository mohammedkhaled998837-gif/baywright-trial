"""
The credit calls page: who to ring about the money they are holding.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_calls

HEADERS = ("CUSTOMER", "NAME", "NUMBER", "OPEN", "LIMIT", "OVER")


@report_group.command("credit-calls")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_calls_command(app: AppContext, csv_target: str | None) -> int:
    """Every customer past their credit limit, with the number to ring."""
    found = app.read(credit_calls.calls)
    rows = [
        [
            call.customer,
            call.name,
            call.phone or "",
            call.open.format(),
            call.limit.format(),
            call.over.format(),
        ]
        for call in found.calls
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "calls": len(found.calls),
                "over": found.over.format(),
                "ringable": found.ringable,
                "customers": [
                    {
                        "customer": call.customer,
                        "name": call.name,
                        "phone": call.phone,
                        "open": call.open.format(),
                        "limit": call.limit.format(),
                        "over": call.over.format(),
                    }
                    for call in found.calls
                ],
            }
        )
        return 0
    if not found.calls:
        emit_line("no customer is past their credit limit")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.calls)} customers over their limit, {found.over.format()} past, "
        f"{found.ringable} with a number to ring"
    )
    return 0
