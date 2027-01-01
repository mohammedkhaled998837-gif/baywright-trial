"""The unbilled page: the charges that never made it onto a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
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
@CSV_OPTION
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

    def closing() -> str:
        waiting = sum(entry.amount.cents for entry in found)
        oldest = found[0].period_start.isoformat()
        return f"{len(found)} charges worth {format_cents(waiting)} have no bill, from {oldest}"

    return emit_report(
        app,
        headers=CHARGE_HEADERS,
        rows=rows,
        target=csv_target,
        label="charges",
        document=lambda: (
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
        ),
        empty="every priced charge is on a bill",
        closing=closing,
    )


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

    def closing() -> str:
        waiting = sum(entry.amount.cents for entry in found)
        return f"{len(found)} periods have charges with no bill, worth {format_cents(waiting)}"

    return emit_report(
        app,
        headers=PERIOD_HEADERS,
        rows=rows,
        target=csv_target,
        label="periods",
        document=lambda: (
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
        ),
        empty="every priced charge is on a bill",
        closing=closing,
    )
