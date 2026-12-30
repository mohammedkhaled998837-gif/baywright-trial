"""The bill-check page: whether every bill still adds up to its own lines.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_check

CHECK_HEADERS = ("INVOICE", "CUSTOMER", "LINES", "LINES TOTAL", "SUBTOTAL", "TAX", "TOTAL", "OFF")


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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_check_command(app: AppContext, show_all: bool, csv_target: str | None) -> int:
    """Check every bill's lines, tax and total against the sums the bill states."""
    found = app.read(bill_check.bills if show_all else bill_check.disagreements)
    rows = [_cells(bill) for bill in found]
    if csv_target is not None:
        return emit_csv(headers=CHECK_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("every bill adds up to its own lines")
        return 0
    emit_line(render_table(CHECK_HEADERS, rows))
    if show_all:
        wrong = sum(1 for bill in found if bill.disagrees)
        emit_line(f"{len(found)} bills, {wrong} that do not add up")
    else:
        emit_line(f"{len(found)} bills do not add up to their own lines")
    return 0
