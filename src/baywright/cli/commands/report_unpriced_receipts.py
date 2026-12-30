"""The unpriced-receipts page: posted deliveries no handling charge covers.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import unpriced_work

RECEIPT_HEADERS = ("RECEIPT", "SUPPLIER", "POSTED", "DAYS")


@report_group.command("unpriced-receipts")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the waiting as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def unpriced_receipts_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """The posted receipts no handling charge has picked up yet."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(unpriced_work.receipts, as_of=today)
    rows = [
        [entry.number, entry.supplier, entry.posted_on.isoformat(), str(entry.days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=RECEIPT_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "receipts": [
                    {
                        "receipt": entry.number,
                        "supplier": entry.supplier,
                        "posted": entry.posted_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every posted receipt is priced")
        return 0
    emit_line(render_table(RECEIPT_HEADERS, rows))
    oldest = found[0]
    emit_line(
        f"{len(found)} receipts priced nowhere, the oldest {oldest.days} days from "
        f"{oldest.posted_on.isoformat()}"
    )
    return 0
