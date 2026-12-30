"""Commands for the master data: items, locations, partners and lots.

Each command does the same four things in the same order: parse the input into a
spec, open one transaction, call the store, and render the result. Nothing else
happens here, which is why every command fits on a screen.
"""

from __future__ import annotations

import click

from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_json, emit_line, emit_outcome, emit_record, emit_records
from baywright.cli.render.master_records import (
    ITEM_HEADERS,
    LOCATION_HEADERS,
    item_dict,
    item_row,
    location_dict,
    location_row,
)
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import (
    HandlingClass,
    LocationKind,
    RecordStatus,
    StorageRequirement,
    UnitOfMeasure,
)
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store


@click.group("item")
def item_group() -> None:
    """Stock items: the catalogue every document refers to."""


@click.group("location")
def location_group() -> None:
    """Storage locations, in aisle, bay and level coordinates."""


@item_group.command("add")
@click.option("--sku", required=True, help="Stock keeping unit, unique.")
@click.option("--name", required=True, help="Display name.")
@click.option("--uom", type=click.Choice([u.value for u in UnitOfMeasure]), default="each")
@click.option("--handling", type=click.Choice([h.value for h in HandlingClass]), default="standard")
@click.option(
    "--storage", type=click.Choice([s.value for s in StorageRequirement]), default="ambient"
)
@click.option("--weight-g", type=click.IntRange(min=0), default=None, help="Unit weight in grams.")
@click.option("--units-per-case", type=click.IntRange(min=2), default=None)
@click.option("--shelf-life-days", type=click.IntRange(min=1), default=None)
@click.pass_obj
def item_add(
    app: AppContext,
    sku: str,
    name: str,
    uom: str,
    handling: str,
    storage: str,
    weight_g: int | None,
    units_per_case: int | None,
    shelf_life_days: int | None,
) -> int:
    """Register an item."""
    spec = validate_spec(
        ItemSpec,
        sku=sku,
        name=name,
        uom=uom,
        handling_class=handling,
        storage_requirement=storage,
        weight_grams=weight_g,
        units_per_case=units_per_case,
        shelf_life_days=shelf_life_days,
    )
    item = app.write(item_store.create, spec=spec)
    if app.json_output:
        emit_json(item_dict(item))
    else:
        emit_line(f"item {item.sku} created ({item.name}, {item.uom.value})")
    return 0


@item_group.command("list")
@click.option("--status", type=click.Choice([s.value for s in RecordStatus]), default=None)
@click.option("--limit", type=click.IntRange(1, 500), default=50, show_default=True)
@click.pass_obj
def item_list(app: AppContext, status: str | None, limit: int) -> int:
    """List items by SKU."""
    database = app.require_database()
    found = item_store.list_items(
        database.read(), status=None if status is None else RecordStatus(status), limit=limit
    )
    emit_records(
        app,
        found,
        key="items",
        headers=ITEM_HEADERS,
        row=item_row,
        as_dict=item_dict,
        empty="no items",
    )
    return 0


@item_group.command("show")
@click.argument("sku")
@click.pass_obj
def item_show(app: AppContext, sku: str) -> int:
    """Show one item by SKU."""
    database = app.require_database()
    item = item_store.require_by_sku(database.read(), sku)
    emit_record(app, item, headers=ITEM_HEADERS, row=item_row, as_dict=item_dict)
    return 0


def _set_item_status(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    sku: str,
    status: RecordStatus,
) -> item_store.Item:
    """Block, archive or re-activate one item, named by its SKU."""
    item = item_store.require_by_sku(tx, sku)
    return item_store.set_status(
        tx, ids=ids, clock=clock, actor=actor, identifier=item.id, status=status
    )


def _rename_item(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, sku: str, name: str
) -> item_store.Item:
    """Rename the item with this SKU."""
    item = item_store.require_by_sku(tx, sku)
    return item_store.rename(tx, ids=ids, clock=clock, actor=actor, item_id=item.id, name=name)


def _resize_location(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    code: str,
    capacity: Quantity,
) -> location_store.Location:
    """Change how much the location with this code can hold."""
    place = location_store.require_by_code(tx, code)
    return location_store.resize(
        tx, ids=ids, clock=clock, actor=actor, location_id=place.id, capacity=capacity
    )


@item_group.command("rename")
@click.argument("sku")
@click.option("--name", "name", required=True, help="The name the catalogue should carry.")
@click.pass_obj
def item_rename(app: AppContext, sku: str, name: str) -> int:
    """Correct an item's name, keeping what it used to be called on the record."""
    updated = app.write(_rename_item, sku=sku, name=name)
    emit_outcome(
        app,
        updated,
        message=f"item {updated.sku} is now called {updated.name}",
        as_dict=item_dict,
    )
    return 0


@location_group.command("resize")
@click.argument("code")
@click.option("--capacity", required=True, help="New capacity in item units, for example 500.")
@click.pass_obj
def location_resize(app: AppContext, code: str, capacity: str) -> int:
    """Change how much a location can hold, refusing less than it already holds."""
    updated = app.write(
        _resize_location, code=code, capacity=Quantity.parse(capacity, field="capacity")
    )
    emit_outcome(
        app,
        updated,
        message=f"location {updated.code} now holds up to {updated.capacity.format()}",
        as_dict=location_dict,
    )
    return 0


@item_group.command("set-status")
@click.argument("sku")
@click.argument("status", type=click.Choice([s.value for s in RecordStatus]))
@click.pass_obj
def item_set_status(app: AppContext, sku: str, status: str) -> int:
    """Block, archive or re-activate an item."""
    updated = app.write(_set_item_status, sku=sku, status=RecordStatus(status))
    emit_outcome(
        app,
        updated,
        message=f"item {updated.sku} is now {updated.status.value}",
        as_dict=item_dict,
    )
    return 0


@item_group.command("reorder")
@click.argument("sku")
@click.option(
    "--at",
    "point_text",
    default=None,
    help="Level to reorder at, for example 20 or 12.5.",
)
@click.option("--clear", "clear", is_flag=True, help="Remove the level: nobody decided.")
@click.pass_obj
def item_reorder(app: AppContext, sku: str, point_text: str | None, clear: bool) -> int:
    """Record the level this item should be reordered at, or clear it."""
    if point_text is not None and clear:
        raise click.UsageError("give --at or --clear, not both")
    if point_text is None and not clear:
        return _show_reorder(app, sku)
    point = None if point_text is None else Quantity.parse(point_text, field="at")
    updated = app.write(_set_reorder, sku=sku, point=point)
    if app.json_output:
        emit_json(item_dict(updated))
        return 0
    if updated.reorder_point is None:
        emit_line(f"{updated.sku} has no reorder level: nobody decided one")
        return 0
    emit_line(f"{updated.sku} is reordered at {updated.reorder_point.format()}")
    return 0


def _show_reorder(app: AppContext, sku: str) -> int:
    """Print the level this item has now, without changing it."""
    database = app.require_database()
    found = item_store.require_by_sku(database.read(), sku)
    if app.json_output:
        emit_json(item_dict(found))
        return 0
    if found.reorder_point is None:
        emit_line(f"{found.sku} has no reorder level: nobody decided one")
        return 0
    emit_line(f"{found.sku} is reordered at {found.reorder_point.format()}")
    return 0


def _set_reorder(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, sku: str, point: Quantity | None
) -> item_store.Item:
    """Set the reorder level on the item with this SKU."""
    item = item_store.require_by_sku(tx, sku)
    return item_store.set_reorder_point(
        tx, ids=ids, clock=clock, actor=actor, item_id=item.id, point=point
    )


@location_group.command("add")
@click.option("--code", required=True, help="Location code, unique.")
@click.option("--aisle", type=click.IntRange(0, 999), required=True)
@click.option("--bay", type=click.IntRange(0, 999), required=True)
@click.option("--level", type=click.IntRange(0, 99), required=True)
@click.option("--capacity", required=True, help="Capacity in item units, for example 500 or 12.5.")
@click.option("--kind", type=click.Choice([k.value for k in LocationKind]), default="pick")
@click.option("--max-lots", type=click.IntRange(1, 100), default=1, show_default=True)
@click.option("--mixed-items", is_flag=True, help="Allow more than one item in this location.")
@click.option("--single-lot", is_flag=True, help="Forbid more than one lot per item here.")
@click.option("--storage", type=click.Choice([s.value for s in StorageRequirement]), default=None)
@click.pass_obj
def location_add(
    app: AppContext,
    code: str,
    aisle: int,
    bay: int,
    level: int,
    capacity: str,
    kind: str,
    max_lots: int,
    mixed_items: bool,
    single_lot: bool,
    storage: str | None,
) -> int:
    """Register a storage location."""
    spec = validate_spec(
        LocationSpec,
        code=code,
        kind=kind,
        aisle=aisle,
        bay=bay,
        level=level,
        capacity=Quantity.parse(capacity, field="capacity"),
        max_lots=max_lots,
        allow_mixed_items=mixed_items,
        allow_mixed_lots=not single_lot,
        storage_requirement=storage,
    )
    place = app.write(location_store.create, spec=spec)
    if app.json_output:
        emit_json(location_dict(place))
    else:
        emit_line(
            f"location {place.code} created "
            f"({place.coordinate}, capacity {place.capacity.format()})"
        )
    return 0


@location_group.command("list")
@LIMIT_OPTION
@click.pass_obj
def location_list(app: AppContext, limit: int) -> int:
    """List locations in pick order."""
    database = app.require_database()
    found = location_store.list_locations(database.read(), limit=limit)
    emit_records(
        app,
        found,
        key="locations",
        headers=LOCATION_HEADERS,
        row=location_row,
        as_dict=location_dict,
        empty="no locations",
    )
    return 0


@location_group.command("show")
@click.argument("code")
@click.pass_obj
def location_show(app: AppContext, code: str) -> int:
    """Show one location by code."""
    database = app.require_database()
    place = location_store.require_by_code(database.read(), code)
    emit_record(app, place, headers=LOCATION_HEADERS, row=location_row, as_dict=location_dict)
    return 0
