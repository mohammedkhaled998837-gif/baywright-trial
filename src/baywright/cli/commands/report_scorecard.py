"""The customer scorecard: one line per customer, every report's figure in the same row."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import scorecard


def _row(entry: scorecard.Scorecard) -> list[str]:
    """One customer as a row of the page."""
    return [
        entry.customer,
        entry.name,
        entry.billed.format(),
        entry.received.format(),
        str(entry.orders),
        f"{entry.fill_rate * 100:.1f}%",
        "" if entry.days_to_pay is None else str(entry.days_to_pay),
        entry.charged_after_issue.format(),
        entry.open_now.format(),
    ]


@report_group.command("scorecard")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the window by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--months",
    "months",
    type=int,
    default=scorecard.DEFAULT_MONTHS,
    show_default=True,
    help="How many months back the window reaches.",
)
@click.option(
    "--customer",
    "customer",
    default=None,
    help="Only this customer's row.",
)
@CSV_OPTION
@click.pass_obj
def scorecard_command(
    app: AppContext,
    as_of: str | None,
    months: int,
    customer: str | None,
    csv_target: str | None,
) -> int:
    """One row per customer: billed, received, orders, fill, days to pay and open money."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(scorecard.report, as_of=day, months=months)
    if customer is not None:
        found = [entry for entry in found if entry.customer == customer]
    return emit_report(
        app,
        headers=(
            "CUSTOMER",
            "NAME",
            "BILLED",
            "RECEIVED",
            "ORDERS",
            "FILL",
            "DAYS TO PAY",
            "CHARGED",
            "OPEN",
        ),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "as_of": day.isoformat(),
            "months": months,
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "name": entry.name,
                    "billed": entry.billed.format(),
                    "received": entry.received.format(),
                    "orders": entry.orders,
                    "fill": round(entry.fill_rate, 4),
                    "days_to_pay": entry.days_to_pay,
                    "charged": entry.charged_after_issue.format(),
                    "open": entry.open_now.format(),
                    "limit": None if entry.limit is None else entry.limit.format(),
                    "held": entry.held,
                }
                for entry in found
            ],
        },
        empty=f"no customer has traded in the last {months} months",
        closing=lambda: f"{len(found)} customers over {months} months",
    )
