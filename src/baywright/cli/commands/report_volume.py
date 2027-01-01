"""The handling-volume page: how many documents, how much on them, what each earned."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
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
@CSV_OPTION
@click.pass_obj
def volume_command(app: AppContext, by_month: bool, csv_target: str | None) -> int:
    """How many documents were handled, and what each one earned."""
    headers = MONTH_HEADERS if by_month else KIND_HEADERS
    found = app.read(volume.by_month if by_month else volume.by_kind)
    rows = [_cells(row, row.key) for row in found]
    label = "months" if by_month else "kinds"

    def closing() -> str:
        documents = sum(row.documents for row in found)
        charged = sum(row.amount.cents for row in found)
        return f"{documents} documents, {format_cents(charged)} charged"

    return emit_report(
        app,
        headers=headers,
        rows=rows,
        target=csv_target,
        label=label,
        document=lambda: (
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
        ),
        empty="no handling charge has been priced yet",
        closing=closing,
    )
