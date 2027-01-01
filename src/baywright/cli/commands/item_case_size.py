"""Correcting how many units an item's case holds, under the item group.

Its own module because the item commands already fill a page; the group object is imported from
there so the command sits under ``bay item`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.master_data import item_group
from baywright.cli.context import AppContext
from baywright.cli.fields import item_measure
from baywright.store import item_case_size


@item_group.command("case-size")
@click.argument("sku")
@click.option("--units", "units", type=int, default=None, help="Units in one case.")
@click.option("--clear", "clear", is_flag=True, help="Remove the case size: nobody knows it.")
@click.pass_obj
def item_case_size_command(app: AppContext, sku: str, units: int | None, clear: bool) -> int:
    """Record how many units a case holds, or clear it when nobody knows."""
    return item_measure(
        app,
        sku,
        "units",
        units,
        clear,
        field="units_per_case",
        read=lambda item: item.units_per_case,
        write=lambda item_id: app.write(item_case_size.set_case_size, item_id=item_id, units=units),
        missing="case size",
        describe=lambda amount: f" holds {amount} a case",
    )
