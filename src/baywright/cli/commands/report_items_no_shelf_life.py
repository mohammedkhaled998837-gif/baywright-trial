"""The undated-items page: active items with no shelf life."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_no_shelf_life


@report_group.command("items-no-shelf-life")
@CSV_OPTION
@click.pass_obj
def items_no_shelf_life_command(app: AppContext, csv_target: str | None) -> int:
    """Active items with no shelf life, which is stock that never expires on paper."""
    found = app.read(items_no_shelf_life.items_without_shelf_life)
    return item_names(
        app,
        found,
        csv_target,
        empty="every active item has a shelf life",
        closing=f"{len(found)} active items have no shelf life",
    )
