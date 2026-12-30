"""One lot in full, under the lot group.

Its own module because :mod:`baywright.cli.commands.lots` already fills a page; the group object is
imported from there so the command sits under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.lots import lot_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import lot_show


@lot_group.command("show")
@click.argument("reference")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to age the lot against, YYYY-MM-DD. Default: today.",
)
@click.pass_obj
def lot_show_command(app: AppContext, reference: str, as_of: str | None) -> int:
    """Show one lot in full: its item, supplier, dates, status and what is left."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    detail = app.read(lot_show.detail, reference=reference, as_of=day)
    if app.json_output:
        emit_json(
            {
                "code": detail.code,
                "sku": detail.sku,
                "item_name": detail.item_name,
                "supplier": detail.supplier,
                "received_on": detail.received_on,
                "expires_on": detail.expires_on,
                "age_days": detail.age_days,
                "days_left": detail.days_left,
                "status": detail.status,
                "hold_reason": detail.hold_reason,
                "quantity": detail.quantity.format(),
                "places": detail.places,
            }
        )
        return 0
    emit_line(f"lot {detail.code} of {detail.sku} {detail.item_name}")
    if detail.supplier:
        emit_line(f"supplier {detail.supplier}")
    emit_line(f"received {detail.received_on}, expires {detail.expires_on or 'never'}")
    if detail.days_left is None:
        emit_line(f"{detail.age_days} days old, no expiry to count down")
    else:
        emit_line(f"{detail.age_days} days old, {detail.days_left} days of shelf life left")
    emit_line(f"status {detail.status}")
    if detail.hold_reason:
        emit_line(f"held because {detail.hold_reason}")
    emit_line(f"{detail.quantity.format()} units in {detail.places} places")
    return 0
