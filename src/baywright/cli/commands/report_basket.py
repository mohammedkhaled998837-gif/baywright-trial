"""The basket page: how many different items each customer's orders hold.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import basket

BASKET_HEADERS = ("CUSTOMER", "NAME", "ITEMS", "ORDERS", "PER ORDER")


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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def basket_command(
    app: AppContext, as_of: str | None, window_days: int, csv_target: str | None
) -> int:
    """How many different items each customer's orders hold."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(basket.report, as_of=day, window_days=window_days)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=BASKET_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line(f"no customer ordered in the last {window_days} days")
        return 0
    emit_line(render_table(BASKET_HEADERS, rows))
    emit_line(f"{len(found)} customers, the widest basket is {found[0].items} items")
    return 0
