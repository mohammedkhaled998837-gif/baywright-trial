"""The charges page: what was added to bills after they were issued, by customer."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.money import sum_money
from baywright.store import fees


@report_group.command("fees")
@CSV_OPTION
@click.pass_obj
def fees_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer was charged after issue, the most charged first."""
    found = app.read(fees.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "CHARGES", "TAKEN BACK", "AMOUNT"),
        rows=[
            [entry.customer, str(entry.charges), str(entry.reversals), entry.amount.format()]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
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
        },
        empty="nothing has been charged after issue",
        closing=lambda: (
            f"{len(found)} customers, {sum_money([entry.amount for entry in found]).format()} "
            "added after issue"
        ),
    )
