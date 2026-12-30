"""The unbilled page: the charges that never made it onto a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import unbilled

CHARGE_HEADERS = ("CHARGE", "KIND", "PERIOD START", "PERIOD END", "AMOUNT")
PERIOD_HEADERS = ("PERIOD START", "PERIOD END", "KIND", "CHARGES", "AMOUNT")


@report_group.command("unbilled")
@click.option(
    "--by-period",
    "by_period",
    is_flag=True,
    help="One line per period priced instead of one line per charge.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def unbilled_command(app: AppContext, by_period: bool, csv_target: str | None) -> int:
    """The priced work no live bill has asked a customer to pay for."""
    if by_period:
        return _by_period(app, csv_target)
    found = app.read(unbilled.charges)
    rows = [
        [
            entry.charge_id,
            entry.kind,
            entry.period_start.isoformat(),
            entry.period_end.isoformat(),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CHARGE_HEADERS, rows=rows, target=csv_target, label="charges")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "total": app.read(unbilled.total).format(),
                "charges": [
                    {
                        "charge": entry.charge_id,
                        "kind": entry.kind,
                        "period_start": entry.period_start.isoformat(),
                        "period_end": entry.period_end.isoformat(),
                        "amount": entry.amount.format(),
                        "currency": entry.currency,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every priced charge is on a bill")
        return 0
    emit_line(render_table(CHARGE_HEADERS, rows))
    waiting = sum(entry.amount.cents for entry in found)
    oldest = found[0].period_start.isoformat()
    emit_line(f"{len(found)} charges worth {_money(waiting)} have no bill, from {oldest}")
    return 0


def _by_period(app: AppContext, csv_target: str | None) -> int:
    """The same charges gathered by the period that priced them."""
    found = app.read(unbilled.by_period)
    rows = [
        [
            entry.period_start.isoformat(),
            entry.period_end.isoformat(),
            entry.kind,
            str(entry.charges),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=PERIOD_HEADERS, rows=rows, target=csv_target, label="periods")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "periods": [
                    {
                        "period_start": entry.period_start.isoformat(),
                        "period_end": entry.period_end.isoformat(),
                        "kind": entry.kind,
                        "charges": entry.charges,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every priced charge is on a bill")
        return 0
    emit_line(render_table(PERIOD_HEADERS, rows))
    waiting = sum(entry.amount.cents for entry in found)
    emit_line(f"{len(found)} periods have charges with no bill, worth {_money(waiting)}")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
