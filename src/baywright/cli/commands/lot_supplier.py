"""Recording which supplier a lot came from, under the lot group.

Its own module because the lot commands already fill a page; the group object is imported from
there so the command sits under ``bay lot`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.lots import lot_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import lot_supplier, lots, partners


@lot_group.command("supplier")
@click.argument("reference")
@click.option("--supplier", "supplier_code", default=None, help="Partner code of the supplier.")
@click.option(
    "--clear", "clear", is_flag=True, help="Remove the supplier: nobody knows who sent it."
)
@click.pass_obj
def lot_supplier_command(
    app: AppContext, reference: str, supplier_code: str | None, clear: bool
) -> int:
    """Record which supplier a lot came from, or clear it when nobody knows."""
    if supplier_code is not None and clear:
        raise click.UsageError("give --supplier or --clear, not both")
    if supplier_code is None and not clear:
        lot = app.read(lambda tx: lots.resolve(tx, reference))
        codes = app.read(partners.codes_by_id)
        current = codes.get(lot.supplier_id, "") if lot.supplier_id else ""
        if app.json_output:
            emit_json({"code": lot.code, "supplier": current})
        elif current:
            emit_line(f"lot {lot.code} came from {current}")
        else:
            emit_line(f"lot {lot.code} names no supplier")
        return 0
    lot_id = app.read(lambda tx: lots.resolve(tx, reference).id)
    changed = app.write(
        lot_supplier.set_supplier,
        lot_id=lot_id,
        supplier_code=None if clear else supplier_code,
    )
    if app.json_output:
        emit_json({"code": changed.code, "supplier": changed.after})
        return 0
    if not changed.after:
        emit_line(f"lot {changed.code} names no supplier now")
        return 0
    emit_line(f"lot {changed.code} came from {changed.after}")
    return 0
