"""The slipped-promise page: bills whose payment day was given more than once.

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
from baywright.store import promise_slips

SLIP_HEADERS = ("INVOICE", "CUSTOMER", "MOVES", "DATES", "OPEN")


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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def promise_slips_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Which bills have had their payment day moved, and how often."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(promise_slips.report, as_of=day)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=SLIP_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line(f"no bill has had its payment day moved as of {day.isoformat()}")
        return 0
    emit_line(render_table(SLIP_HEADERS, rows))
    emit_line(f"{len(found)} bills, {sum(entry.moves for entry in found)} promises between them")
    return 0
