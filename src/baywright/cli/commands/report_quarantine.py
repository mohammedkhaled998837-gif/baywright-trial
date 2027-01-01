"""The quarantine page: the stock that is not for sale, and the reason it is not."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import quarantine


@report_group.command("quarantine")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the holds by, YYYY-MM-DD. Default: today.",
)
@CSV_OPTION
@click.pass_obj
def quarantine_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """The lots held or rejected, with how long and how much."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(quarantine.report, as_of=day)
    return emit_report(
        app,
        headers=("LOT", "ITEM", "STATUS", "SINCE", "DAYS", "QUANTITY", "REASON"),
        rows=[
            [
                entry.lot,
                entry.item_sku,
                entry.status,
                "" if entry.since is None else entry.since.isoformat(),
                "" if entry.days is None else str(entry.days),
                entry.quantity.format(),
                entry.reason,
            ]
            for entry in found.entries
        ],
        target=csv_target,
        label="quarantined lots",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "held": found.held,
            "rejected": found.rejected,
            "held_quantity": found.held_quantity.format(),
            "rejected_quantity": found.rejected_quantity.format(),
            "lots": [
                {
                    "lot": entry.lot,
                    "item": entry.item_sku,
                    "status": entry.status,
                    "since": None if entry.since is None else entry.since.isoformat(),
                    "days": entry.days,
                    "quantity": entry.quantity.format(),
                    "reason": entry.reason,
                    "expires_at": (
                        None if entry.expires_at is None else entry.expires_at.isoformat()
                    ),
                }
                for entry in found.entries
            ],
        },
        empty=f"nothing is held or rejected as of {found.as_of.isoformat()}",
        closing=lambda: (
            f"{found.held} held ({found.held_quantity.format()}), "
            f"{found.rejected} rejected ({found.rejected_quantity.format()})"
        ),
    )
