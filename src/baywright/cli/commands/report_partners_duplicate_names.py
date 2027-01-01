"""The shared-partner page: one company on two records."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_duplicate_names


@report_group.command("partners-duplicate-names")
@CSV_OPTION
@click.pass_obj
def partners_duplicate_names_command(app: AppContext, csv_target: str | None) -> int:
    """Names two or more partners answer to, which is one company on two records."""
    found = app.read(partners_duplicate_names.names)
    return emit_report(
        app,
        headers=("NAME", "CODES"),
        rows=[[row.name, ", ".join(row.codes)] for row in found],
        target=csv_target,
        label="names",
        document=lambda: {
            "count": len(found),
            "names": [{"name": row.name, "codes": list(row.codes)} for row in found],
        },
        empty="every partner answers to its own name",
        closing=lambda: f"{len(found)} names are shared by more than one partner",
    )
