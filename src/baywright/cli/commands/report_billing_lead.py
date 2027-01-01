"""The billing-lag page: how long after a period ends the bill goes out."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import billing_lead

BILL_HEADERS = ("INVOICE", "CUSTOMER", "PERIOD END", "ISSUED", "DAYS")
MONTH_HEADERS = ("MONTH", "BILLS", "AVERAGE DAYS", "WORST DAYS")


@report_group.command("billing-lead")
@click.option(
    "--by-month",
    "by_month",
    is_flag=True,
    help="One line per month billed for instead of one line per bill.",
)
@CSV_OPTION
@click.pass_obj
def billing_lead_command(app: AppContext, by_month: bool, csv_target: str | None) -> int:
    """How long each bill waited between the period ending and the bill going out."""
    if by_month:
        return _by_month(app, csv_target)
    found = app.read(billing_lead.bills)
    rows = [
        [
            entry.number,
            entry.customer,
            entry.period_end.isoformat(),
            entry.issued_on.isoformat(),
            str(entry.days),
        ]
        for entry in found
    ]

    def closing() -> str:
        slowest = found[0]
        return f"{len(found)} bills, the slowest was {slowest.number} at {slowest.days} days"

    return emit_report(
        app,
        headers=BILL_HEADERS,
        rows=rows,
        target=csv_target,
        label="bills",
        document=lambda: (
            {
                "count": len(found),
                "bills": [
                    {
                        "invoice": entry.number,
                        "customer": entry.customer,
                        "period_end": entry.period_end.isoformat(),
                        "issued": entry.issued_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no bill has been issued yet",
        closing=closing,
    )


def _by_month(app: AppContext, csv_target: str | None) -> int:
    """The same bills, one line per month billed for."""
    found = app.read(billing_lead.monthly)
    rows = [
        [entry.month, str(entry.bills), str(entry.days), str(entry.worst_days)] for entry in found
    ]

    def closing() -> str:
        return f"{len(found)} months billed, {sum(entry.bills for entry in found)} bills"

    return emit_report(
        app,
        headers=MONTH_HEADERS,
        rows=rows,
        target=csv_target,
        label="months",
        document=lambda: (
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no bill has been issued yet",
        closing=closing,
    )
