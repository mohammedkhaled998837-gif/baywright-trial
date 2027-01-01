"""The loose-items page: active items with no case size."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_no_case_size


@report_group.command("items-no-case-size")
@CSV_OPTION
@click.pass_obj
def items_no_case_size_command(app: AppContext, csv_target: str | None) -> int:
    """Active items with no units per case, so every order is picked as singles."""
    found = app.read(items_no_case_size.items_without_case_size)
    return item_names(
        app,
        found,
        csv_target,
        empty="every active item has a case size",
        closing=f"{len(found)} active items have no case size",
    )
