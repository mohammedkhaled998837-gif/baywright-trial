"""The shared-name page: items two SKUs answer to."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import items_duplicate_names


@report_group.command("items-duplicate-names")
@CSV_OPTION
@click.pass_obj
def items_duplicate_names_command(app: AppContext, csv_target: str | None) -> int:
    """Names two or more items answer to, which is a pick waiting to go wrong."""
    found = app.read(items_duplicate_names.names)
    return emit_report(
        app,
        headers=("NAME", "SKUS"),
        rows=[[row.name, ", ".join(row.skus)] for row in found],
        target=csv_target,
        label="names",
        document=lambda: {
            "count": len(found),
            "names": [{"name": row.name, "skus": list(row.skus)} for row in found],
        },
        empty="every item answers to its own name",
        closing=lambda: f"{len(found)} names are shared by more than one item",
    )
