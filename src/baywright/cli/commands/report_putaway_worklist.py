"""
The putaway worklist: what is still waiting for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import putaway_worklist

HEADERS = ("NUMBER", "POSTED", "AGE", "SKU", "LOT", "CLAIMED", "PLACED", "LEFT")


@report_group.command("putaway-worklist")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=putaway_worklist.MAX_ROWS,
    show_default=True,
    help="How many receipts to look through.",
)
@click.option(
    "--sku",
    "sku",
    default=None,
    help="Only the waiting lines of this item, by SKU.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the lines as CSV to this file, or to stdout with -.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the wait against, YYYY-MM-DD. Default: today.",
)
@click.pass_obj
def putaway_worklist_command(
    app: AppContext, limit: int, as_of: str | None, sku: str | None, csv_target: str | None
) -> int:
    """Every posted receipt line still waiting to reach a shelf, oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(putaway_worklist.worklist, as_of=day, limit=limit, sku=sku)
    rows = [
        [
            line.number,
            line.posted_on.isoformat(),
            str(line.age_days),
            line.sku,
            line.lot_code or "-",
            line.claimed.format(),
            line.placed.format(),
            line.outstanding.format(),
        ]
        for line in found.lines
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="lines")
    if app.json_output:
        emit_json(
            {
                "receipts": found.receipts,
                "lines": len(found.lines),
                "outstanding": found.outstanding.format(),
                "oldest": found.oldest,
                "work": [
                    {
                        "number": line.number,
                        "posted_on": line.posted_on.isoformat(),
                        "age_days": line.age_days,
                        "sku": line.sku,
                        "lot": line.lot_code,
                        "claimed": line.claimed.format(),
                        "placed": line.placed.format(),
                        "outstanding": line.outstanding.format(),
                    }
                    for line in found.lines
                ],
            }
        )
        return 0
    if not found.lines:
        emit_line("every posted line has reached a shelf")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.lines)} lines waiting, {found.outstanding.format()} in total, "
        f"oldest {found.oldest} days"
    )
    return 0
