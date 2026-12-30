"""
The chase list: who to ring about stock still waiting for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import chase_list

HEADERS = ("RECEIPT", "SUPPLIER", "NUMBER", "AGE", "OUTSTANDING")


@report_group.command("chase-list")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--limit",
    "limit",
    type=int,
    default=chase_list.MAX_ROWS,
    show_default=True,
    help="How many receipts to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def chase_list_command(
    app: AppContext, as_of: str | None, limit: int, csv_target: str | None
) -> int:
    """The receipts with stock waiting, and the supplier to ring about each."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(chase_list.chase_list, as_of=day, limit=limit)
    rows = [
        [
            chase.number,
            chase.supplier,
            chase.phone or "",
            str(chase.age_days),
            chase.outstanding.format(),
        ]
        for chase in found.chases
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "receipts": found.receipts,
                "ringable": found.ringable,
                "outstanding": found.outstanding.format(),
                "chases": [
                    {
                        "number": chase.number,
                        "supplier": chase.supplier,
                        "phone": chase.phone,
                        "age_days": chase.age_days,
                        "outstanding": chase.outstanding.format(),
                    }
                    for chase in found.chases
                ],
            }
        )
        return 0
    if not found.chases:
        emit_line("nothing is waiting for a shelf, so nothing to chase")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.chases)} receipts to chase, {found.outstanding.format()} waiting, "
        f"{found.ringable} with a number to ring"
    )
    return 0
