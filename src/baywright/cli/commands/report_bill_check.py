"""The bill-check page: whether every bill still adds up to its own lines."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bill_check


def _cells(bill: bill_check.BillCheck) -> list[str]:
    """One rendered row, with the part that is off named in the last column."""
    return [
        bill.number,
        bill.customer,
        str(bill.lines),
        bill.lines_total.format(),
        bill.subtotal.format(),
        bill.tax.format(),
        bill.total.format(),
        bill.reasons,
    ]


@report_group.command("bill-check")
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    help="List the bills that add up as well as the ones that do not.",
)
@CSV_OPTION
@click.pass_obj
def bill_check_command(app: AppContext, show_all: bool, csv_target: str | None) -> int:
    """Check every bill's lines, tax and total against the sums the bill states."""
    found = app.read(bill_check.bills if show_all else bill_check.disagreements)

    def closing() -> str:
        if show_all:
            wrong = sum(1 for bill in found if bill.disagrees)
            return f"{len(found)} bills, {wrong} that do not add up"
        return f"{len(found)} bills do not add up to their own lines"

    return emit_report(
        app,
        headers=("INVOICE", "CUSTOMER", "LINES", "LINES TOTAL", "SUBTOTAL", "TAX", "TOTAL", "OFF"),
        rows=[_cells(bill) for bill in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "invoice": bill.number,
                    "customer": bill.customer,
                    "lines": bill.lines,
                    "lines_total": bill.lines_total.format(),
                    "subtotal": bill.subtotal.format(),
                    "tax": bill.tax.format(),
                    "total": bill.total.format(),
                    "off": bill.reasons,
                }
                for bill in found
            ],
        },
        empty="every bill adds up to its own lines",
        closing=closing,
    )
