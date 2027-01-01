"""The receipt lead-time page: how long a delivery waited before it was posted."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lead_times

RECEIPT_HEADERS = ("RECEIPT", "SUPPLIER", "OPENED", "POSTED", "DAYS")
SUPPLIER_HEADERS = ("SUPPLIER", "RECEIPTS", "AVERAGE DAYS", "WORST DAYS")


@report_group.command("receipt-lead")
@click.option(
    "--by-supplier",
    "by_supplier",
    is_flag=True,
    help="One line per supplier instead of one line per receipt.",
)
@CSV_OPTION
@click.pass_obj
def receipt_lead_command(app: AppContext, by_supplier: bool, csv_target: str | None) -> int:
    """How long deliveries waited between arriving and being posted."""
    if by_supplier:
        return _by_supplier(app, csv_target)
    found = app.read(lead_times.receipts)
    rows = [
        [
            entry.number,
            entry.supplier,
            entry.opened_on.isoformat(),
            entry.posted_on.isoformat(),
            str(entry.days),
        ]
        for entry in found
    ]

    def closing() -> str:
        slowest = found[0]
        return f"{len(found)} receipts, the slowest was {slowest.number} at {slowest.days} days"

    return emit_report(
        app,
        headers=RECEIPT_HEADERS,
        rows=rows,
        target=csv_target,
        label="receipts",
        document=lambda: (
            {
                "count": len(found),
                "receipts": [
                    {
                        "receipt": entry.number,
                        "supplier": entry.supplier,
                        "opened": entry.opened_on.isoformat(),
                        "posted": entry.posted_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no receipt has been posted yet",
        closing=closing,
    )


def _by_supplier(app: AppContext, csv_target: str | None) -> int:
    """The same receipts, one line per supplier, the slowest first."""
    found = app.read(lead_times.by_supplier)
    rows = [
        [entry.supplier, str(entry.receipts), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]

    def closing() -> str:
        return f"{len(found)} suppliers, the slowest averages {found[0].days} days"

    return emit_report(
        app,
        headers=SUPPLIER_HEADERS,
        rows=rows,
        target=csv_target,
        label="suppliers",
        document=lambda: (
            {
                "count": len(found),
                "suppliers": [
                    {
                        "supplier": entry.supplier,
                        "receipts": entry.receipts,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no receipt has been posted yet",
        closing=closing,
    )
