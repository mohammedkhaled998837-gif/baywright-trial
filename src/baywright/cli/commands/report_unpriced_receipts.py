"""The unpriced-receipts page: posted deliveries no handling charge covers."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import unpriced_work


@report_group.command("unpriced-receipts")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the waiting as of this day, YYYY-MM-DD; today when left out.",
)
@CSV_OPTION
@click.pass_obj
def unpriced_receipts_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """The posted receipts no handling charge has picked up yet."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(unpriced_work.receipts, as_of=today)

    def closing() -> str:
        oldest = found[0]
        return (
            f"{len(found)} receipts priced nowhere, the oldest {oldest.days} days from "
            f"{oldest.posted_on.isoformat()}"
        )

    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "POSTED", "DAYS"),
        rows=[
            [entry.number, entry.supplier, entry.posted_on.isoformat(), str(entry.days)]
            for entry in found
        ],
        target=csv_target,
        label="receipts",
        document=lambda: {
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
        },
        empty="every posted receipt is priced",
        closing=closing,
    )
