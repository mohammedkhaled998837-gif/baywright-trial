"""The stock-age page: what has been sitting longest, and when it expires.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.quantity import Quantity
from baywright.store import stock_age

AGE_HEADERS = ("LOT", "ITEM", "QUANTITY", "ARRIVED", "DAYS HELD", "EXPIRES")


def _row(entry: stock_age.AgedLot) -> list[str]:
    """One lot as a row of the page."""
    return [
        entry.lot,
        entry.item_sku,
        entry.quantity.format(),
        entry.arrived_on.isoformat(),
        str(entry.days_held),
        "" if entry.expires_on is None else entry.expires_on.isoformat(),
    ]


@report_group.command("stock-age")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to age the stock by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--older-than",
    "older_than",
    type=int,
    default=None,
    help="Only the lots that have been here at least this many days.",
)
@click.option(
    "--expiring-within",
    "expiring_within",
    type=int,
    default=None,
    help="Only the lots whose shelf life ends inside this many days, expired ones included.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_age_command(
    app: AppContext,
    as_of: str | None,
    older_than: int | None,
    expiring_within: int | None,
    csv_target: str | None,
) -> int:
    """How long the stock has sat, the longest-held lot first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(
        stock_age.report, as_of=day, older_than=older_than, expiring_within=expiring_within
    )
    if csv_target is not None:
        return emit_csv(
            headers=AGE_HEADERS,
            rows=[_row(entry) for entry in found],
            target=csv_target,
            label="lots",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "count": len(found),
                "quantity": _total(found),
                "lots": [
                    {
                        "lot": entry.lot,
                        "item": entry.item_sku,
                        "quantity": entry.quantity.format(),
                        "arrived": entry.arrived_on.isoformat(),
                        "days_held": entry.days_held,
                        "expires_on": (
                            None if entry.expires_on is None else entry.expires_on.isoformat()
                        ),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line(f"no lot is holding stock as of {day.isoformat()}")
        return 0
    emit_line(render_table(AGE_HEADERS, [_row(entry) for entry in found]))
    emit_line(f"{len(found)} lots holding {_total(found)}")
    return 0


def _total(found: list[stock_age.AgedLot]) -> str:
    """Everything the listed lots are holding, added up as one quantity."""
    return Quantity(sum(entry.quantity.milli for entry in found)).format()
