"""Reports a manager reads: what shipped against what was ordered.

A report is read-only, so it runs on the read side of the database and stores
nothing. The fill rate answers one question - of what customers asked for in a
window, how much left the building - and it reads the shipment moves, so a
part-shipped order shows up as short instead of disappearing.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import reports

FILL_HEADERS = ("ORDER", "ORDERED", "SHIPPED", "FILL")
OCCUPANCY_HEADERS = (
    "LOCATION",
    "KIND",
    "CAPACITY",
    "USED",
    "FREE",
    "FILL",
)


@click.group("report")
def report_group() -> None:
    """Reports: what the warehouse promised and what it sent."""


@report_group.command("fill-rate")
@click.option("--from", "period_start", required=True, help="First day, YYYY-MM-DD.")
@click.option("--to", "period_end", required=True, help="Day the period ends, YYYY-MM-DD.")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer, the worst served first.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def fill_rate_command(
    app: AppContext,
    period_start: str,
    period_end: str,
    by_customer: bool,
    csv_target: str | None,
) -> int:
    """Report what shipped against what was ordered in a window."""
    start = day_from_text(period_start, field="from")
    end = day_from_text(period_end, field="to")
    if by_customer:
        return _fill_by_customer(app, start, end, csv_target)
    database = app.require_database()
    report = reports.fill_rate(database.read(), period_start=start, period_end=end)
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "orders": [
                    {
                        "order_id": order.order_id,
                        "number": order.number,
                        "ordered": order.ordered.format(),
                        "shipped": order.shipped.format(),
                        "fill": round(order.rate, 4),
                    }
                    for order in report.orders
                ],
                "count": len(report.orders),
                "ordered": report.ordered.format(),
                "shipped": report.shipped.format(),
                "fill": round(report.rate, 4),
            }
        )
        return 0
    if not report.orders:
        emit_line("no orders shipped in this period")
        return 0
    rows = [
        [
            order.number,
            order.ordered.format(),
            order.shipped.format(),
            f"{order.rate * 100:.1f}%",
        ]
        for order in report.orders
    ]
    emit_line(render_table(list(FILL_HEADERS), rows))
    emit_line(
        f"{len(report.orders)} orders, {report.shipped.format()} of "
        f"{report.ordered.format()} units shipped ({report.rate * 100:.1f}%)"
    )
    return 0


CUSTOMER_FILL_HEADERS = ("CUSTOMER", "ORDERS", "ORDERED", "SHIPPED", "FILL")


def _fill_by_customer(app: AppContext, start: date, end: date, csv_target: str | None) -> int:
    """The same window, one line per customer, the worst served first."""
    found = app.read(reports.fill_by_customer, period_start=start, period_end=end)
    rows = [
        [
            entry.customer,
            str(entry.orders),
            entry.ordered.format(),
            entry.shipped.format(),
            f"{entry.rate * 100:.1f}%",
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(
            headers=CUSTOMER_FILL_HEADERS, rows=rows, target=csv_target, label="customers"
        )
    if app.json_output:
        emit_json(
            {
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "orders": entry.orders,
                        "ordered": entry.ordered.format(),
                        "shipped": entry.shipped.format(),
                        "fill": round(entry.rate, 4),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no orders shipped in this period")
        return 0
    emit_line(render_table(CUSTOMER_FILL_HEADERS, rows))
    worst = found[0]
    emit_line(
        f"{len(found)} customers, the worst served is {worst.customer} at {worst.rate * 100:.1f}%"
    )
    return 0


@report_group.command("occupancy")
@click.pass_obj
def occupancy_command(app: AppContext) -> int:
    """Report how full every location is, fullest first."""
    database = app.require_database()
    found = reports.occupancy(database.read())
    if app.json_output:
        emit_json(
            {
                "locations": [
                    {
                        "code": place.code,
                        "kind": place.kind,
                        "capacity": place.capacity.format(),
                        "used": place.used.format(),
                        "free": place.free.format(),
                        "utilisation": round(place.utilisation, 4),
                    }
                    for place in found
                ],
                "count": len(found),
            }
        )
        return 0
    if not found:
        emit_line("no locations")
        return 0
    rows = [
        [
            place.code,
            place.kind,
            place.capacity.format(),
            place.used.format(),
            place.free.format(),
            f"{place.utilisation * 100:.1f}%",
        ]
        for place in found
    ]
    emit_line(render_table(list(OCCUPANCY_HEADERS), rows))
    return 0
