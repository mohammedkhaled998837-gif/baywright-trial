"""The unweighed-items page: active items with no weight recorded."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_no_weight


@report_group.command("items-no-weight")
@CSV_OPTION
@click.pass_obj
def items_no_weight_command(app: AppContext, csv_target: str | None) -> int:
    """Active items with no weight, so a carrier has nothing to price by."""
    found = app.read(items_no_weight.items_without_weight)
    return item_names(
        app,
        found,
        csv_target,
        empty="every active item has a weight",
        closing=f"{len(found)} active items have no weight",
    )
