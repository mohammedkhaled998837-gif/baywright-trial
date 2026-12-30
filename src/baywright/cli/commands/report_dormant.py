"""The dormant customers page: who stopped buying, and what they were worth.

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
from baywright.money import sum_money
from baywright.store import dormant

DORMANT_HEADERS = ("CUSTOMER", "NAME", "LAST ORDER", "LAST PAID", "QUIET DAYS", "BILLED", "OWES")


def _row(entry: dormant.DormantCustomer) -> list[str]:
    """One quiet customer as a row of the page."""
    return [
        entry.customer,
        entry.name,
        "" if entry.last_order is None else entry.last_order.isoformat(),
        "" if entry.last_payment is None else entry.last_payment.isoformat(),
        "" if entry.quiet_days is None else str(entry.quiet_days),
        entry.billed_last_year.format(),
        entry.open_money.format(),
    ]


@report_group.command("dormant")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the customers by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--quiet-days",
    "quiet_days",
    type=int,
    default=dormant.DEFAULT_QUIET_DAYS,
    show_default=True,
    help="How long a customer must have neither ordered nor paid to count as quiet.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def dormant_command(
    app: AppContext, as_of: str | None, quiet_days: int, csv_target: str | None
) -> int:
    """The customers who have stopped ordering, the ones worth the most first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(dormant.report, as_of=day, quiet_days=quiet_days)
    if csv_target is not None:
        return emit_csv(
            headers=DORMANT_HEADERS,
            rows=[_row(entry) for entry in found],
            target=csv_target,
            label="dormant customers",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "quiet_days": quiet_days,
                "count": len(found),
                "billed": sum_money([entry.billed_last_year for entry in found]).format(),
                "customers": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "last_order": (
                            None if entry.last_order is None else entry.last_order.isoformat()
                        ),
                        "last_payment": (
                            None if entry.last_payment is None else entry.last_payment.isoformat()
                        ),
                        "quiet_days": entry.quiet_days,
                        "billed": entry.billed_last_year.format(),
                        "owes": entry.open_money.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line(f"every customer has ordered or paid inside {quiet_days} days")
        return 0
    emit_line(render_table(DORMANT_HEADERS, [_row(entry) for entry in found]))
    billed = sum_money([entry.billed_last_year for entry in found])
    emit_line(f"{len(found)} quiet customers, {billed.format()} billed to them in the last year")
    return 0
