"""The disputed-bills page: the bills being argued about, one row each."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import disputed_bills


@report_group.command("disputed-bills")
@CSV_OPTION
@click.pass_obj
def disputed_bills_command(app: AppContext, csv_target: str | None) -> int:
    """The bills being argued about, one row each, oldest argument first."""
    found = app.read(disputed_bills.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "PERIOD", "REASON", "TOTAL"),
        rows=[
            [bill.customer, bill.number, bill.period, bill.reason, bill.total.format()]
            for bill in found
        ],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "customer": bill.customer,
                    "number": bill.number,
                    "period": bill.period,
                    "reason": bill.reason,
                    "total": bill.total.format(),
                }
                for bill in found
            ],
        },
        empty="no bill is being argued about",
        closing=lambda: (
            f"{len(found)} bills argued about, {app.read(disputed_bills.money).format()} held back"
        ),
    )
