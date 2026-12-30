"""The unannounced-receipts page: draft receipts with no expected date.

Its own module because the receipt reports in :mod:`baywright.cli.commands.report_receipts`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipts_no_expected

EMPTY_HEADERS = ("RECEIPT", "SUPPLIER", "WRITTEN AT")


@report_group.command("receipts-no-expected")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipts_no_expected_command(app: AppContext, csv_target: str | None) -> int:
    """Draft receipts with no expected date, so nothing plans the dock for them."""
    found = app.read(receipts_no_expected.receipts_without_a_date)
    rows = [[row.number, row.supplier, row.created_at] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "receipts": [
                    {"number": row.number, "supplier": row.supplier, "created_at": row.created_at}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every draft receipt has an expected date")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} draft receipts have no expected date")
    return 0
