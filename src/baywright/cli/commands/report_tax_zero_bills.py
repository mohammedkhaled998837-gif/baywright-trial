"""The zero-tax page: bills that went out charged at no tax."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import tax_zero_bills


@report_group.command("tax-zero-bills")
@CSV_OPTION
@click.pass_obj
def tax_zero_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that went out charged at no tax at all, with the money they carried."""
    found = app.read(tax_zero_bills.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "PERIOD", "TOTAL"),
        rows=[[bill.customer, bill.number, bill.period, bill.total.format()] for bill in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "customer": bill.customer,
                    "number": bill.number,
                    "period": bill.period,
                    "total": bill.total.format(),
                }
                for bill in found
            ],
        },
        empty="no bill has been charged at no tax",
        closing=lambda: (
            f"{len(found)} bills at no tax, "
            f"{app.read(tax_zero_bills.money).format()} charged without it"
        ),
    )
