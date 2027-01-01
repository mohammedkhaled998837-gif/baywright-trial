"""The dispute-money page: what the arguments are holding, by customer."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import dispute_money


@report_group.command("dispute-money")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Judge the age of the arguments as of this day, YYYY-MM-DD; today when left out.",
)
@CSV_OPTION
@click.pass_obj
def dispute_money_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """What each customer's open arguments are holding back."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(dispute_money.by_customer, as_of=today)

    def closing() -> str:
        held = sum(entry.money.cents for entry in found)
        share = app.read(dispute_money.share, as_of=today)
        return (
            f"{len(found)} customers hold {format_cents(held)} ({share / 100:.1f}% of what is owed)"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "DISPUTES", "HELD", "OLDEST DAYS"),
        rows=[
            [entry.customer, str(entry.disputes), entry.money.format(), str(entry.oldest_days)]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "as_of": today.isoformat(),
            "share_basis_points": app.read(dispute_money.share, as_of=today),
            "customers": [
                {
                    "customer": entry.customer,
                    "disputes": entry.disputes,
                    "held": entry.money.format(),
                    "oldest_days": entry.oldest_days,
                }
                for entry in found
            ],
        },
        empty="no bill is under dispute",
        closing=closing,
    )
