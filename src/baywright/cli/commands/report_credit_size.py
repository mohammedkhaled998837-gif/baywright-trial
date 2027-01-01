"""The credit-size page: how big the corrections are."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_size


@report_group.command("credit-size")
@CSV_OPTION
@click.pass_obj
def credit_size_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer's credit notes are worth, the largest average first."""
    found = app.read(credit_size.by_customer)

    def closing() -> str:
        biggest = found[0]
        return (
            f"{len(found)} customers, the largest note is {biggest.customer} at "
            f"{biggest.average.format()}"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "NOTES", "CREDITED", "AVERAGE"),
        rows=[
            [entry.customer, str(entry.notes), entry.amount.format(), entry.average.format()]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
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
        },
        empty="no credit note has been given",
        closing=closing,
    )
