"""The promise report: how each customer's word has held up, in counts and money."""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import promises

PROMISE_HEADERS = ("CUSTOMER", "KEPT", "BROKEN", "STANDING", "BROKEN MONEY", "PROMISED MONEY")


def promise_row(record: promises.PromiseRecord) -> list[str]:
    """One customer's promises as a table row."""
    return [
        record.customer,
        str(record.kept),
        str(record.broken),
        str(record.standing),
        record.broken_money.format(),
        record.standing_money.format(),
    ]


def promise_dict(record: promises.PromiseRecord) -> dict[str, object]:
    """One customer's promises as a JSON-ready mapping."""
    return {
        "customer": record.customer,
        "kept": record.kept,
        "broken": record.broken,
        "standing": record.standing,
        "broken_money": record.broken_money.format(),
        "standing_money": record.standing_money.format(),
    }


MONTH_HEADERS = ("MONTH", "MADE", "KEPT", "BROKEN", "STANDING", "BROKEN MONEY")


def _by_month(app: AppContext, day: date, csv_target: str | None) -> int:
    """The promises by the month they were made for, oldest first."""
    found = app.read(promises.by_month, as_of=day)
    rows = [
        [
            entry.month,
            str(entry.made),
            str(entry.kept),
            str(entry.broken),
            str(entry.standing),
            entry.broken_money.format(),
        ]
        for entry in found
    ]

    def closing() -> str:
        broken = sum(entry.broken for entry in found)
        return f"{len(found)} months, {broken} promises broken"

    return emit_report(
        app,
        headers=MONTH_HEADERS,
        rows=rows,
        target=csv_target,
        label="months",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "made": entry.made,
                        "kept": entry.kept,
                        "broken": entry.broken,
                        "standing": entry.standing,
                        "broken_money": entry.broken_money.format(),
                    }
                    for entry in found
                ],
            }
        ),
        empty=f"no customer has promised a payment day as of {day.isoformat()}",
        closing=closing,
    )


@report_group.command("promises")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the promises by, YYYY-MM-DD. Default: today.",
)
@click.option("--customer", default=None, help="Only this partner's promises.")
@CSV_OPTION
@click.option(
    "--by-month",
    "by_month",
    is_flag=True,
    help="One line per month the promises were made for, instead of per customer.",
)
@click.pass_obj
def promises_command(
    app: AppContext,
    as_of: str | None,
    customer: str | None,
    by_month: bool,
    csv_target: str | None,
) -> int:
    """How each customer's promises held up: kept, broken and still standing."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    if by_month:
        return _by_month(app, day, csv_target)
    found = app.read(promises.reliability, as_of=day, customer=customer)
    return emit_report(
        app,
        headers=PROMISE_HEADERS,
        rows=[promise_row(record) for record in found],
        target=csv_target,
        label="customers",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "customers": [promise_dict(record) for record in found],
                "count": len(found),
            }
        ),
        empty=f"no customer has promised a payment day as of {day.isoformat()}",
    )
