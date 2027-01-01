"""The silence page: when each customer last paid, and what is still owed."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import last_payment


def _days(days: int | None) -> str:
    """How the silence reads: a number of days, or that nothing has ever come in."""
    return "never" if days is None else str(days)


@report_group.command("last-payment")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Measure the silence as of this day, YYYY-MM-DD; today when left out.",
)
@CSV_OPTION
@click.pass_obj
def last_payment_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """How long since each customer who owes money last paid anything."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(last_payment.by_customer, as_of=today)
    return emit_report(
        app,
        headers=("CUSTOMER", "LAST PAID", "DAYS", "OWED"),
        rows=[
            [
                entry.customer,
                "never" if entry.last_paid is None else entry.last_paid.isoformat(),
                _days(entry.days),
                entry.open.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "as_of": today.isoformat(),
            "customers": [
                {
                    "customer": entry.customer,
                    "last_paid": (None if entry.last_paid is None else entry.last_paid.isoformat()),
                    "days": entry.days,
                    "owed": entry.open.format(),
                }
                for entry in found
            ],
        },
        empty="no customer owes anything",
        closing=lambda: f"{len(found)} customers owe money, the quietest is {found[0].customer}",
    )
