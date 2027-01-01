"""The draft-receipt page: deliveries opened and never posted."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import draft_receipts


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
@CSV_OPTION
@click.pass_obj
def draft_receipts_command(
    app: AppContext, as_of: str | None, older_than: int | None, csv_target: str | None
) -> int:
    """Which deliveries were opened and never posted, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_receipts.report, as_of=day)
    if older_than is not None:
        found = [row for row in found if row.days_open >= older_than]
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "OPENED", "DAYS OPEN", "LINES"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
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
        },
        empty=f"no receipt is still in draft as of {day.isoformat()}",
        closing=lambda: f"{len(found)} drafts waiting to be posted",
    )
