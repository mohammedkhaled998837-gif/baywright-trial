"""The handling-volume page: how many documents, how much on them, what each earned.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import volume

KIND_HEADERS = ("KIND", "DOCUMENTS", "QUANTITY", "CHARGED", "EACH")
MONTH_HEADERS = ("MONTH", "DOCUMENTS", "QUANTITY", "CHARGED", "EACH")


def _cells(row: volume.DocumentVolume, key: str) -> list[str]:
    """One rendered row, whichever way the documents were gathered."""
    return [
        key,
        str(row.documents),
        row.quantity,
        row.amount.format(),
        row.average.format(),
    ]


@report_group.command("handling-volume")
@click.option(
    "--by-month",
    "by_month",
    is_flag=True,
    help="One line per month the period started in instead of one line per kind.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def volume_command(app: AppContext, by_month: bool, csv_target: str | None) -> int:
    """How many documents were handled, and what each one earned."""
    headers = MONTH_HEADERS if by_month else KIND_HEADERS
    found = app.read(volume.by_month if by_month else volume.by_kind)
    rows = [_cells(row, row.key) for row in found]
    label = "months" if by_month else "kinds"
    if csv_target is not None:
        return emit_csv(headers=headers, rows=rows, target=csv_target, label=label)
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "total": app.read(volume.total).format(),
                "rows": [
                    {
                        "key": row.key,
                        "documents": row.documents,
                        "quantity": row.quantity,
                        "charged": row.amount.format(),
                        "each": row.average.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no handling charge has been priced yet")
        return 0
    emit_line(render_table(headers, rows))
    documents = sum(row.documents for row in found)
    charged = sum(row.amount.cents for row in found)
    emit_line(f"{documents} documents, {_money(charged)} charged")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
