"""The order-rhythm page: how often each customer orders and how big the orders are."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import order_frequency


def _row(entry: order_frequency.CustomerFrequency) -> list[str]:
    """One customer as a row of the page."""
    return [
        entry.customer,
        entry.name,
        str(entry.orders),
        entry.quantity.format(),
        entry.average.format(),
        "" if entry.last_order is None else entry.last_order.isoformat(),
    ]


@report_group.command("order-frequency")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the window by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--days",
    "window_days",
    type=int,
    default=order_frequency.DEFAULT_WINDOW_DAYS,
    show_default=True,
    help="How many days back the window reaches.",
)
@CSV_OPTION
@click.pass_obj
def order_frequency_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """How often each customer orders, the most frequent first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(order_frequency.report, as_of=day, window_days=window_days)
    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "ORDERS", "QUANTITY", "AVERAGE", "LAST ORDER"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "as_of": day.isoformat(),
            "window_days": window_days,
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "name": entry.name,
                    "orders": entry.orders,
                    "quantity": entry.quantity.format(),
                    "average": entry.average.format(),
                    "last_order": (
                        None if entry.last_order is None else entry.last_order.isoformat()
                    ),
                }
                for entry in found
            ],
        },
        empty=f"no customer ordered in the last {window_days} days",
        closing=lambda: f"{len(found)} customers ordering inside {window_days} days",
    )
