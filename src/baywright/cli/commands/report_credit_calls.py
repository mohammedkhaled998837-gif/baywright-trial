"""
The credit calls page: who to ring about the money they are holding.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_calls


@report_group.command("credit-calls")
@CSV_OPTION
@click.pass_obj
def credit_calls_command(app: AppContext, csv_target: str | None) -> int:
    """Every customer past their credit limit, with the number to ring."""
    found = app.read(credit_calls.calls)
    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "NUMBER", "OPEN", "LIMIT", "OVER"),
        rows=[
            [
                call.customer,
                call.name,
                call.phone or "",
                call.open.format(),
                call.limit.format(),
                call.over.format(),
            ]
            for call in found.calls
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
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
        },
        empty="no customer is past their credit limit",
        closing=lambda: (
            f"{len(found.calls)} customers over their limit, {found.over.format()} past, "
            f"{found.ringable} with a number to ring"
        ),
    )
