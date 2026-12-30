"""The reports about work: what the building did, what is late, what cannot be filled.

The money reports live in :mod:`baywright.cli.commands.report_finance`; these four read
the move ledger and the order book - throughput by day, orders past their promised day,
orders that cannot be filled, and bills nobody has asked about. It is the split the stores
already make, and both files register on the same group, so the help reads as one list.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import allocation, backorder, chase, shortage, throughput

THROUGHPUT_HEADERS = ("DAY", "MOVES", "RECEIVED", "SHIPPED", "CORRECTED")
LATE_HEADERS = ("ORDER", "CUSTOMER", "WANTED", "DAYS LATE", "ORDERED", "SHIPPED", "SHORT")
SHORTAGE_HEADERS = ("ORDER", "CUSTOMER", "LINES", "ORDERED", "ALLOCATED", "SHORT")
UNCHASED_HEADERS = ("INVOICE", "CUSTOMER", "OPEN", "DAYS OPEN", "SINCE REMINDER")


@report_group.command("throughput")
@click.option("--from", "period_start", required=True, help="First day, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day after the last, YYYY-MM-DD.")
@click.pass_obj
def throughput_command(app: AppContext, period_start: str, period_end: str) -> int:
    """Report what the warehouse did each day: moves in, moves out, corrections."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    database = app.require_database()
    days = throughput.daily(database.read(), period_start=start, period_end=end)
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "days": [
                    {
                        "day": day.day.isoformat(),
                        "moves": day.moves,
                        "received": day.received.format(),
                        "shipped": day.shipped.format(),
                        "corrected": day.corrected.format(),
                    }
                    for day in days
                ],
                "count": len(days),
            }
        )
        return 0
    if not days:
        emit_line("no stock moved in this period")
        return 0
    rows = [
        [
            day.day.isoformat(),
            str(day.moves),
            day.received.format(),
            day.shipped.format(),
            day.corrected.format(),
        ]
        for day in days
    ]
    emit_line(render_table(THROUGHPUT_HEADERS, rows))
    emit_line(f"{len(days)} days with moves, {sum(day.moves for day in days)} moves in total")
    return 0


@report_group.command("late-orders")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge lateness by, YYYY-MM-DD. Default: today.",
)
@click.pass_obj
def late_orders_command(app: AppContext, as_of: str | None) -> int:
    """Report the open orders whose requested day has passed."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    database = app.require_database()
    found = backorder.late(database.read(), as_of=day)
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "orders": [
                    {
                        "number": order.number,
                        "customer": order.customer,
                        "requested_on": order.requested_on.isoformat(),
                        "days_late": order.days_late,
                        "ordered": order.ordered.format(),
                        "shipped": order.shipped.format(),
                        "short": order.short.format(),
                    }
                    for order in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no order is late")
        return 0
    rows = [
        [
            order.number,
            order.customer,
            order.requested_on.isoformat(),
            str(order.days_late),
            order.ordered.format(),
            order.shipped.format(),
            order.short.format(),
        ]
        for order in found
    ]
    emit_line(render_table(LATE_HEADERS, rows))
    emit_line(f"{len(found)} orders late as of {day.isoformat()}")
    return 0


@report_group.command("shortages")
@click.option(
    "--strategy",
    type=click.Choice([strategy.value for strategy in allocation.Strategy]),
    default=allocation.Strategy.FEFO.value,
    help="How stock is chosen for the plan. Default: fefo.",
)
@click.pass_obj
def shortages_command(app: AppContext, strategy: str) -> int:
    """Report the open orders that cannot be filled, the shortest first."""
    database = app.require_database()
    found = shortage.short_orders(
        database.read(),
        strategy=allocation.Strategy(strategy),
        now=app.clock.now(),
    )
    if app.json_output:
        emit_json(
            {
                "strategy": strategy,
                "orders": [
                    {
                        "number": order.number,
                        "customer": order.customer,
                        "lines": order.lines,
                        "ordered": order.ordered.format(),
                        "allocated": order.allocated.format(),
                        "shortage": order.shortage.format(),
                    }
                    for order in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("every open order can be filled")
        return 0
    rows = [
        [
            order.number,
            order.customer,
            str(order.lines),
            order.ordered.format(),
            order.allocated.format(),
            order.shortage.format(),
        ]
        for order in found
    ]
    emit_line(render_table(SHORTAGE_HEADERS, rows))
    emit_line(f"{len(found)} orders short, planned against one shelf in promise order")
    return 0


@report_group.command("unchased")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the window by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--within-days",
    "within_days",
    default=14,
    show_default=True,
    help="A reminder this recent counts as having asked.",
)
@click.pass_obj
def unchased_command(app: AppContext, as_of: str | None, within_days: int) -> int:
    """Report the open bills nobody has asked about inside the window."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    database = app.require_database()
    found = chase.unchased(database.read(), as_of=day, within_days=within_days)
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "within_days": within_days,
                "invoices": [
                    {
                        "number": entry.number,
                        "customer": entry.customer,
                        "open": entry.open.format(),
                        "currency": entry.currency,
                        "days_open": entry.days_open,
                        "days_since_reminder": entry.days_since_reminder,
                    }
                    for entry in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("every open bill has been asked about inside the window")
        return 0
    rows = [
        [
            entry.number,
            entry.customer,
            entry.open.format(),
            str(entry.days_open),
            "never" if entry.days_since_reminder is None else str(entry.days_since_reminder),
        ]
        for entry in found
    ]
    emit_line(render_table(UNCHASED_HEADERS, rows))
    emit_line(f"{len(found)} open bills nobody has asked about in {within_days} days")
    return 0
