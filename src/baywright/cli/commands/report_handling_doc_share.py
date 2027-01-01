"""The handling-share-by-kind page: what part of the units handled each kind is."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import handling_doc_share


@report_group.command("handling-kind-share")
@CSV_OPTION
@click.pass_obj
def handling_kind_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the units handled each kind of document is."""
    found = app.read(handling_doc_share.by_kind)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} kinds, {top.kind} is {percent(top_share)}% of the units"

    return emit_report(
        app,
        headers=("KIND", "DOCUMENTS", "UNITS", "SHARE %"),
        rows=[
            [row.kind, str(row.documents), str(row.units), percent(share)] for row, share in found
        ],
        target=csv_target,
        label="kinds",
        document=lambda: {
            "count": len(found),
            "kinds": [
                {
                    "kind": row.kind,
                    "documents": row.documents,
                    "units": row.units,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no handling charge has been priced yet",
        closing=closing,
    )
