"""The credit-use page: how much of each customer's limit is already used."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import credit_use


@report_group.command("credit-use")
@click.option(
    "--over",
    "over_only",
    is_flag=True,
    help="Only the customers who owe more than their limit allows.",
)
@CSV_OPTION
@click.pass_obj
def credit_use_command(app: AppContext, over_only: bool, csv_target: str | None) -> int:
    """Each customer's credit limit against what they already owe."""
    found = app.read(credit_use.over_limit if over_only else credit_use.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "LIMIT", "OPEN", "HEADROOM", "USED %"),
        rows=[
            [
                entry.customer,
                entry.name,
                entry.limit.format(),
                entry.open.format(),
                entry.headroom.format(),
                percent(entry.used),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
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
        },
        empty="no customer has a credit limit recorded",
        closing=lambda: (
            f"{len(found)} limits, the fullest is {found[0].customer} at {percent(found[0].used)}%"
        ),
    )
