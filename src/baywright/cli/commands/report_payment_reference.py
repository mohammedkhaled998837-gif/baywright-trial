"""The unreferenced page: the payments that arrived with nothing to match them to."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import payment_reference


@report_group.command("payment-reference")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the unreferenced payments as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only the cash that has sat unmatched at least this many days.",
)
@CSV_OPTION
@click.pass_obj
def payment_reference_command(
    app: AppContext, as_of: str | None, older_than: int | None, csv_target: str | None
) -> int:
    """The payments that came in without a reference to match them by."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(payment_reference.unreferenced, as_of=today, older_than=older_than)

    def closing() -> str:
        loose = sum(entry.amount.cents for entry in found)
        share = app.read(payment_reference.share, as_of=today)
        return (
            f"{len(found)} payments worth {format_cents(loose)} "
            f"({share / 100:.1f}% of what came in)"
        )

    return emit_report(
        app,
        headers=("INVOICE", "AMOUNT", "PAID", "DAYS"),
        rows=[
            [entry.invoice, entry.amount.format(), entry.paid_on.isoformat(), str(entry.days)]
            for entry in found
        ],
        target=csv_target,
        label="payments",
        document=lambda: {
            "count": len(found),
            "as_of": today.isoformat(),
            "share_basis_points": app.read(payment_reference.share, as_of=today),
            "payments": [
                {
                    "invoice": entry.invoice,
                    "amount": entry.amount.format(),
                    "paid": entry.paid_on.isoformat(),
                    "days": entry.days,
                }
                for entry in found
            ],
        },
        empty="every payment carries a reference",
        closing=closing,
    )
