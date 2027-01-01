"""The never-received page: items nothing ever arrived for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_never_received


@report_group.command("items-never-received")
@CSV_OPTION
@click.pass_obj
def items_never_received_command(app: AppContext, csv_target: str | None) -> int:
    """Active items nothing has arrived for, whose orders can never be filled."""
    found = app.read(items_never_received.items_never_received)
    return item_names(
        app,
        found,
        csv_target,
        empty="every active item has arrived at least once",
        closing=f"{len(found)} active items have never arrived",
    )
