"""The draft-receipt page: deliveries opened and never posted.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import draft_receipts

DRAFT_HEADERS = ("RECEIPT", "SUPPLIER", "OPENED", "DAYS OPEN", "LINES")


def _row(entry: draft_receipts.DraftReceipt) -> list[str]:
    """One draft receipt as a row of the page."""
    return [
        entry.number,
        entry.supplier,
        entry.opened_on.isoformat(),
        str(entry.days_open),
        str(entry.lines),
    ]


@report_group.command("draft-receipts")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to age the drafts by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only the receipts open at least this many days.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def draft_receipts_command(
    app: AppContext, as_of: str | None, older_than: int | None, csv_target: str | None
) -> int:
    """Which deliveries were opened and never posted, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_receipts.report, as_of=day)
    if older_than is not None:
        found = [row for row in found if row.days_open >= older_than]
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=DRAFT_HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "count": len(found),
                "receipts": [
                    {
                        "receipt": entry.number,
                        "supplier": entry.supplier,
                        "opened": entry.opened_on.isoformat(),
                        "days_open": entry.days_open,
                        "lines": entry.lines,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line(f"no receipt is still in draft as of {day.isoformat()}")
        return 0
    emit_line(render_table(DRAFT_HEADERS, rows))
    emit_line(f"{len(found)} drafts waiting to be posted")
    return 0
