"""The missing-deliveries page: receipts that were due and never arrived.

Its own module because the receipt reports in :mod:`baywright.cli.commands.report_receipts`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipts_expected_past

EMPTY_HEADERS = ("RECEIPT", "SUPPLIER", "EXPECTED ON", "DAYS LATE")


@report_group.command("receipts-expected-past")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipts_expected_past_command(app: AppContext, csv_target: str | None) -> int:
    """Receipts that were due and were never received, which nobody is chasing."""
    found = app.read(receipts_expected_past.overdue_receipts)
    rows = [[row.number, row.supplier, row.expected_on, str(row.days_late)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "receipts": [
                    {
                        "number": row.number,
                        "supplier": row.supplier,
                        "expected_on": row.expected_on,
                        "days_late": row.days_late,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no receipt is past its expected date")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} receipts are past their expected date")
    return 0
