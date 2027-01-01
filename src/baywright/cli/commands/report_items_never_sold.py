"""The never-ordered page: active items nobody has ever ordered."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_never_sold


@report_group.command("items-never-sold")
@CSV_OPTION
@click.pass_obj
def items_never_sold_command(app: AppContext, csv_target: str | None) -> int:
    """Active items nobody has ever ordered, which is stock bought on a hope."""
    found = app.read(items_never_sold.items_never_ordered)
    return item_names(
        app,
        found,
        csv_target,
        empty="every active item has been ordered at least once",
        closing=f"{len(found)} active items have never been ordered",
    )
