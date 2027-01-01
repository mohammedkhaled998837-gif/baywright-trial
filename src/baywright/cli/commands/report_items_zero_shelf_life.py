"""The expires-on-arrival page: items with a shelf life of no days."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_zero_shelf_life


@report_group.command("items-zero-shelf-life")
@CSV_OPTION
@click.pass_obj
def items_zero_shelf_life_command(app: AppContext, csv_target: str | None) -> int:
    """Items that expire the day they arrive, which allocation never takes."""
    found = app.read(items_zero_shelf_life.items_with_zero_shelf_life)
    return item_names(
        app,
        found,
        csv_target,
        empty="no active item has a shelf life of zero days",
        closing=f"{len(found)} active items expire the day they arrive",
    )
