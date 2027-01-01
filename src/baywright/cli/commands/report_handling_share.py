"""The handling-share page: how the handling money divides between arrivals and departures."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import handling_share


@report_group.command("handling-share")
@CSV_OPTION
@click.pass_obj
def handling_share_command(app: AppContext, csv_target: str | None) -> int:
    """How the handling money divides between receipts and shipments."""
    found = app.read(handling_share.shares)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} kinds, most of the money is {top.kind} at {percent(top_share)}%"

    return emit_report(
        app,
        headers=("KIND", "DOCUMENTS", "CHARGED", "SHARE %"),
        rows=[
            [row.kind, str(row.documents), row.amount.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="kinds",
        document=lambda: {
            "count": len(found),
            "kinds": [
                {
                    "kind": row.kind,
                    "documents": row.documents,
                    "charged": row.amount.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no handling charge has been priced yet",
        closing=closing,
    )
