"""The receipt lead-time page: how long a delivery waited before it was posted.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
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
    if csv_target is not None:
        return emit_csv(headers=RECEIPT_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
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
        )
        return 0
    if not found:
        emit_line("no receipt has been posted yet")
        return 0
    emit_line(render_table(RECEIPT_HEADERS, rows))
    slowest = found[0]
    emit_line(f"{len(found)} receipts, the slowest was {slowest.number} at {slowest.days} days")
    return 0


def _by_supplier(app: AppContext, csv_target: str | None) -> int:
    """The same receipts, one line per supplier, the slowest first."""
    found = app.read(lead_times.by_supplier)
    rows = [
        [entry.supplier, str(entry.receipts), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SUPPLIER_HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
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
        )
        return 0
    if not found:
        emit_line("no receipt has been posted yet")
        return 0
    emit_line(render_table(SUPPLIER_HEADERS, rows))
    emit_line(f"{len(found)} suppliers, the slowest averages {found[0].days} days")
    return 0
