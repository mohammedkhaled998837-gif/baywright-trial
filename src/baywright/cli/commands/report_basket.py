"""The basket page: how many different items each customer's orders hold."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import basket


def _row(entry: basket.CustomerBasket) -> list[str]:
    """One customer as a row of the page."""
    return [
        entry.customer,
        entry.name,
        str(entry.items),
        str(entry.orders),
        f"{entry.per_order:.2f}",
    ]


@report_group.command("basket")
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
    default=basket.DEFAULT_WINDOW_DAYS,
    show_default=True,
    help="How many days back the window reaches.",
)
@CSV_OPTION
@click.pass_obj
def basket_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """How many different items each customer's orders hold."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(basket.report, as_of=day, window_days=window_days)
    return emit_report(
        app,
        headers=("CUSTOMER", "NAME", "ITEMS", "ORDERS", "PER ORDER"),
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
                    "items": entry.items,
                    "orders": entry.orders,
                    "per_order": round(entry.per_order, 2),
                }
                for entry in found
            ],
        },
        empty=f"no customer ordered in the last {window_days} days",
        closing=lambda: f"{len(found)} customers, the widest basket is {found[0].items} items",
    )
