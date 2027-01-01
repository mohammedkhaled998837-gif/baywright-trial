"""The case-of-one page: items whose case size is one."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import item_names
from baywright.store import items_case_of_one


@report_group.command("items-case-of-one")
@CSV_OPTION
@click.pass_obj
def items_case_of_one_command(app: AppContext, csv_target: str | None) -> int:
    """Items whose case size is one, which is a case in name only."""
    found = app.read(items_case_of_one.items_with_case_of_one)
    return item_names(
        app,
        found,
        csv_target,
        empty="no active item has a case size of one",
        closing=f"{len(found)} active items have a case size of one",
    )
