"""Commands for lots: the stock that arrived on one delivery.

A lot is addressed by the pair of item and code, because the same supplier code
repeats across items. ``--expires`` takes a calendar date and stores the last
instant of that day in UTC, so a lot stays usable through the date printed on the
carton.
"""

from __future__ import annotations

from datetime import datetime, time, timezone

import click

from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_outcome, emit_records
from baywright.cli.render.master_records import LOT_HEADERS, lot_dict, lot_row
from baywright.clock import Clock, day_from_text, day_start
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.spec.base import validate_spec
from baywright.spec.enums import LotStatus
from baywright.spec.lot import LotSpec
from baywright.store import items as item_store
from baywright.store import lots as lot_store
from baywright.store import partners as partner_store
from baywright.store import warehouse
from baywright.store.lots import Lot

LAST_MOMENT = time(23, 59, 59)


def expiry_from_date(text: str, *, field: str = "expires") -> datetime:
    """Turn a calendar date into the last instant of that day in UTC."""
    parsed = day_from_text(text, field=field)
    return datetime.combine(parsed, LAST_MOMENT, tzinfo=timezone.utc)


def received_from_date(app: AppContext, text: str) -> datetime:
    """Store a receipt on the warehouse day entered by the clerk."""
    day = day_from_text(text, field="received")
    offset = warehouse.offset_hours(app.require_database().read())
    return day_start(day, offset_hours=offset)


def _register_lot(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_sku: str,
    code: str,
    supplier_code: str | None,
    received_at: datetime,
    expires_at: datetime | None,
) -> tuple[lot_store.Lot, str]:
    """Register a lot against an item, resolving the codes the operator typed."""
    item = item_store.require_by_sku(tx, item_sku)
    supplier = None if supplier_code is None else partner_store.require_by_code(tx, supplier_code)
    spec = validate_spec(
        LotSpec,
        code=code,
        item_id=item.id,
        supplier_id=None if supplier is None else supplier.id,
        received_at=received_at,
        expires_at=expires_at,
    )
    return lot_store.create(tx, ids=ids, clock=clock, actor=actor, spec=spec), item.sku


def _set_lot_status(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, lot_id: str, status: LotStatus
) -> lot_store.Lot:
    """Hold, release or reject one lot, named by its identifier or its code."""
    lot = lot_store.resolve(tx, lot_id)
    return lot_store.set_status(
        tx, ids=ids, clock=clock, actor=actor, identifier=lot.id, status=status
    )


@click.group("lot")
def lot_group() -> None:
    """Lots: the stock that arrived on one delivery."""


@lot_group.command("add")
@click.option("--item", "item_sku", required=True)
@click.option("--code", required=True)
@click.option("--supplier", "supplier_code", default=None)
@click.option("--expires", default=None, help="Expiry date as YYYY-MM-DD.")
@click.option("--received", default=None, help="Receipt date as YYYY-MM-DD.")
@click.pass_obj
def lot_add(
    app: AppContext,
    item_sku: str,
    code: str,
    supplier_code: str | None,
    expires: str | None,
    received: str | None,
) -> int:
    """Register a lot against an item."""
    lot, sku = app.write(
        _register_lot,
        item_sku=item_sku,
        code=code,
        supplier_code=supplier_code,
        received_at=(
            received_from_date(app, received) if received is not None else app.clock.now()
        ),
        expires_at=None if expires is None else expiry_from_date(expires),
    )
    expiry_text = "" if lot.expires_at is None else f", expires {lot.expires_at.date()}"
    emit_outcome(
        app, lot, message=f"lot {lot.code} created for {sku}{expiry_text}", as_dict=lot_dict
    )
    return 0


@lot_group.command("list")
@click.option("--item", "item_sku", default=None, help="Only lots of this SKU.")
@LIMIT_OPTION
@click.pass_obj
def lot_list(app: AppContext, item_sku: str | None, limit: int) -> int:
    """List lots in expiry order."""
    database = app.require_database()
    item_id = None
    if item_sku is not None:
        item_id = item_store.require_by_sku(database.read(), item_sku).id
    found = lot_store.list_lots(database.read(), item_id=item_id, limit=limit)
    skus = item_store.skus_by_id(database.read())
    codes = partner_store.codes_by_id(database.read())
    emit_records(
        app,
        found,
        key="lots",
        headers=LOT_HEADERS,
        row=lambda entry: lot_row(
            entry,
            item_label=skus.get(entry.item_id),
            supplier_label=codes.get(entry.supplier_id or ""),
        ),
        as_dict=lot_dict,
        empty="no lots",
    )
    return 0


def _hold_lot(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, lot_id: str, reason: str
) -> Lot:
    """Hold the lot named by its identifier or its code."""
    lot = lot_store.resolve(tx, lot_id)
    return lot_store.hold(tx, ids=ids, clock=clock, actor=actor, lot_id=lot.id, reason=reason)


def _release_lot(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, lot_id: str) -> Lot:
    """Release the lot named by its identifier or its code."""
    lot = lot_store.resolve(tx, lot_id)
    return lot_store.release(tx, ids=ids, clock=clock, actor=actor, lot_id=lot.id)


@lot_group.command("hold")
@click.argument("lot_id")
@click.option(
    "--reason",
    "reason",
    required=True,
    help="Why the stock is out of circulation, in words the next person can act on.",
)
@click.pass_obj
def lot_hold(app: AppContext, lot_id: str, reason: str) -> int:
    """Take a lot out of circulation, with the reason written down."""
    updated = app.write(_hold_lot, lot_id=lot_id, reason=reason)
    emit_outcome(
        app,
        updated,
        message=f"lot {updated.code} is held: {updated.hold_reason}",
        as_dict=lot_dict,
    )
    return 0


@lot_group.command("release")
@click.argument("lot_id")
@click.pass_obj
def lot_release(app: AppContext, lot_id: str) -> int:
    """Put a held lot back into circulation."""
    updated = app.write(_release_lot, lot_id=lot_id)
    emit_outcome(
        app,
        updated,
        message=f"lot {updated.code} is available again",
        as_dict=lot_dict,
    )
    return 0


@lot_group.command("set-status")
@click.argument("lot_id")
@click.argument("status", type=click.Choice([s.value for s in LotStatus]))
@click.pass_obj
def lot_set_status(app: AppContext, lot_id: str, status: str) -> int:
    """Hold, release or reject a lot so allocation respects it."""
    updated = app.write(_set_lot_status, lot_id=lot_id, status=LotStatus(status))
    emit_outcome(
        app,
        updated,
        message=f"lot {updated.code} is now {updated.status.value}",
        as_dict=lot_dict,
    )
    return 0
