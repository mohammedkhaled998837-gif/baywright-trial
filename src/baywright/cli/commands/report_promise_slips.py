"""The slipped-promise page: bills whose payment day was given more than once."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import promise_slips


def _row(entry: promise_slips.SlippedPromise) -> list[str]:
    """One slipped promise as a row of the page."""
    return [
        entry.invoice,
        entry.customer,
        str(entry.moves),
        " ".join(day.isoformat() for day in entry.dates),
        entry.open.format(),
    ]


@report_group.command("promise-slips")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the promises by, YYYY-MM-DD. Default: today.",
)
@CSV_OPTION
@click.pass_obj
def promise_slips_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Which bills have had their payment day moved, and how often."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(promise_slips.report, as_of=day)
    return emit_report(
        app,
        headers=("INVOICE", "CUSTOMER", "MOVES", "DATES", "OPEN"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "as_of": day.isoformat(),
            "count": len(found),
            "moves": sum(entry.moves for entry in found),
            "bills": [
                {
                    "invoice": entry.invoice,
                    "customer": entry.customer,
                    "moves": entry.moves,
                    "dates": [moment.isoformat() for moment in entry.dates],
                    "open": entry.open.format(),
                }
                for entry in found
            ],
        },
        empty=f"no bill has had its payment day moved as of {day.isoformat()}",
        closing=lambda: (
            f"{len(found)} bills, {sum(entry.moves for entry in found)} promises between them"
        ),
    )
