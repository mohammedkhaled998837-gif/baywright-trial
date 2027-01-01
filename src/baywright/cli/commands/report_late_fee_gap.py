"""The late-fee-gap page: what the late-fee policy earned and never reached a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import late_fee_gap


@report_group.command("late-fee-gap")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Judge lateness as of this day, YYYY-MM-DD; today when left out.",
)
@CSV_OPTION
@click.pass_obj
def late_fee_gap_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What the late-fee policy has earned on each bill and what the bill asks for."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(late_fee_gap.gaps, as_of=today)

    def closing() -> str:
        gap = sum(entry.gap.cents for entry in found)
        return f"{len(found)} bills, {format_cents(gap)} earned and not on a bill"

    return emit_report(
        app,
        headers=("INVOICE", "CUSTOMER", "DAYS LATE", "QUOTED", "CHARGED", "GAP"),
        rows=[
            [
                entry.invoice,
                entry.customer,
                str(entry.days_late),
                entry.quoted.format(),
                entry.charged.format(),
                entry.gap.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "as_of": today.isoformat(),
            "gap": app.read(late_fee_gap.total, as_of=today).format(),
            "bills": [
                {
                    "invoice": entry.invoice,
                    "customer": entry.customer,
                    "days_late": entry.days_late,
                    "quoted": entry.quoted.format(),
                    "charged": entry.charged.format(),
                    "gap": entry.gap.format(),
                }
                for entry in found
            ],
        },
        empty="no late fee is owed and uncharged",
        closing=closing,
    )
