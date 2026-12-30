"""The charge-mix page: how much of each bill is rent and how much is the work.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import Money
from baywright.store import charge_mix

CUSTOMER_HEADERS = ("CUSTOMER", "RENT", "WORK", "OTHER", "TOTAL", "WORK %")
MONTH_HEADERS = ("MONTH", "RENT", "WORK", "OTHER", "TOTAL", "WORK %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


def _cells(row: charge_mix.ChargeMix, key: str) -> list[str]:
    """One rendered row, whichever kind of bucket it is."""
    return [
        key,
        row.storage.format(),
        row.handling.format(),
        row.other.format(),
        row.total.format(),
        _percent(row.work_share),
    ]


@report_group.command("charge-mix")
@click.option(
    "--by-month",
    "by_month",
    is_flag=True,
    help="One line per month billed for instead of one line per customer.",
)
@click.option(
    "--since",
    "since",
    default=None,
    help="Only bills whose period ended on or after this day, YYYY-MM-DD.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def charge_mix_command(
    app: AppContext, by_month: bool, since: str | None, csv_target: str | None
) -> int:
    """How each customer's bill divides between storage rent and handling work."""
    start = None if since is None else day_from_text(since, field="since")
    if by_month:
        return _by_month(app, start, csv_target)
    found = app.read(charge_mix.by_customer, since=start)
    rows = [_cells(row, row.key) for row in found]
    if csv_target is not None:
        return emit_csv(headers=CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.key,
                        "storage": row.storage.format(),
                        "handling": row.handling.format(),
                        "other": row.other.format(),
                        "total": row.total.format(),
                        "work_share_basis_points": row.work_share,
                        "storage_lines": row.storage_lines,
                        "handling_lines": row.handling_lines,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    billed = sum(row.total.cents for row in found)
    worked = sum(row.handling.cents for row in found)
    share = 0 if billed == 0 else round(worked * 100 / billed, 1)
    emit_line(
        f"{len(found)} customers, {Money(worked).format()} of "
        f"{Money(billed).format()} is handling work ({share}%)"
    )
    return 0


def _by_month(app: AppContext, since: date | None, csv_target: str | None) -> int:
    """The same split, one line per month the billed period ended in."""
    found = app.read(charge_mix.by_month, since=since)
    rows = [_cells(row, row.key) for row in found]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": row.key,
                        "storage": row.storage.format(),
                        "handling": row.handling.format(),
                        "other": row.other.format(),
                        "total": row.total.format(),
                        "work_share_basis_points": row.work_share,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    emit_line(f"{len(found)} months billed")
    return 0
