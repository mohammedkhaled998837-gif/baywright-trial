"""The storage-days page: how many unit-days the storage money bought.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.money import Money
from baywright.store import storage_days

MONTH_HEADERS = ("MONTH", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000")


@report_group.command("storage-days")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def storage_days_command(app: AppContext, csv_target: str | None) -> int:
    """How many unit-days each month's storage charges priced, and what they earned."""
    found = app.read(storage_days.months)
    rows = [
        [
            entry.month,
            str(entry.charges),
            entry.quantity_days,
            entry.amount.format(),
            entry.yield_per_thousand.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "charges": entry.charges,
                        "unit_days": entry.quantity_days,
                        "charged": entry.amount.format(),
                        "per_thousand": entry.yield_per_thousand.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no storage charge has been priced yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    days = sum(entry.quantity_days_milli for entry in found)
    charged = Money(sum(entry.amount.cents for entry in found))
    total = storage_days.StorageMonth(
        month="", charges=len(found), quantity_days_milli=days, amount=charged
    )
    emit_line(f"{len(found)} months, {total.quantity_days} unit-days worth {charged.format()}")
    return 0
