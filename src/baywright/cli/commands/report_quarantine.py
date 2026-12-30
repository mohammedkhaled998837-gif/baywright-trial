"""The quarantine page: the stock that is not for sale, and the reason it is not.

Its own module because the reports in
:mod:`baywright.cli.commands.report_finance` and
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import quarantine

QUARANTINE_HEADERS = ("LOT", "ITEM", "STATUS", "SINCE", "DAYS", "QUANTITY", "REASON")


@report_group.command("quarantine")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the holds by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def quarantine_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """The lots held or rejected, with how long and how much."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(quarantine.report, as_of=day)
    rows = [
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
    ]
    if csv_target is not None:
        return emit_csv(
            headers=QUARANTINE_HEADERS, rows=rows, target=csv_target, label="quarantined lots"
        )
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.entries:
        emit_line(f"nothing is held or rejected as of {found.as_of.isoformat()}")
        return 0
    emit_line(render_table(QUARANTINE_HEADERS, rows))
    emit_line(
        f"{found.held} held ({found.held_quantity.format()}), "
        f"{found.rejected} rejected ({found.rejected_quantity.format()})"
    )
    return 0
