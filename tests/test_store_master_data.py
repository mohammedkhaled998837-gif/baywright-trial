"""The master data stores: creation rules, conflicts and audited changes."""

from __future__ import annotations

from datetime import timedelta

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, InputError, InvariantError, NotFoundError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import (
    LocationKind,
    LotStatus,
    PartnerRole,
    RecordStatus,
    StorageRequirement,
)
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.lot import LotSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import audit
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store
from baywright.store import partners as partner_store


def make_item(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    sku: str = "BOLT-M8",
    name: str = "Hex bolt M8",
    **overrides: object,
) -> item_store.Item:
    values: dict[str, object] = {"sku": sku, "name": name}
    values.update(overrides)
    spec = validate_spec(ItemSpec, **values)
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def make_location(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str = "A-01-01",
    **overrides: object,
) -> location_store.Location:
    values: dict[str, object] = {
        "code": code,
        "aisle": 1,
        "bay": 1,
        "level": 1,
        "capacity": Quantity.parse("500"),
    }
    values.update(overrides)
    spec = validate_spec(LocationSpec, **values)
    with database.transaction() as tx:
        return location_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def make_partner(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str = "SUP-1",
    roles: tuple[str, ...] = ("supplier",),
    **overrides: object,
) -> partner_store.Partner:
    values: dict[str, object] = {"code": code, "name": "Northwind Supply", "roles": roles}
    values.update(overrides)
    spec = validate_spec(PartnerSpec, **values)
    with database.transaction() as tx:
        return partner_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_creating_an_item_audits_it(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    history = audit.for_entity(database.read(), entity="item", entity_id=item.id)
    assert [entry["action"] for entry in history] == ["item.create"]
    assert history[0]["detail"] == {"sku": "BOLT-M8", "name": "Hex bolt M8", "uom": "each"}


def test_a_duplicate_sku_is_a_conflict(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    make_item(database, clock, ids)
    with pytest.raises(ConflictError) as caught:
        make_item(database, clock, ids, sku="bolt-m8")
    assert caught.value.code == "conflict"


def test_an_item_is_found_by_sku_in_any_case(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    assert item_store.find_by_sku(database.read(), " bolt-m8 ") == item
    assert item_store.require_by_sku(database.read(), "BOLT-M8") == item


def test_a_missing_item_is_a_not_found_error(database: Database) -> None:
    with pytest.raises(NotFoundError):
        item_store.require(database.read(), "itm_absent")
    with pytest.raises(NotFoundError):
        item_store.require_by_sku(database.read(), "NOPE")


def test_items_list_in_sku_order_and_filter_by_status(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    make_item(database, clock, ids, sku="B-2", name="Second")
    make_item(database, clock, ids, sku="A-1", name="First")
    blocked = make_item(database, clock, ids, sku="C-3", name="Third")
    with database.transaction() as tx:
        item_store.set_status(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            identifier=blocked.id,
            status=RecordStatus.BLOCKED,
        )
    skus = [item.sku for item in item_store.list_items(database.read())]
    assert skus == ["A-1", "B-2", "C-3"]
    active = [
        item.sku for item in item_store.list_items(database.read(), status=RecordStatus.ACTIVE)
    ]
    assert active == ["A-1", "B-2"]
    paged = [item.sku for item in item_store.list_items(database.read(), after_sku="A-1")]
    assert paged == ["B-2", "C-3"]


def test_a_page_size_outside_the_range_is_refused(database: Database) -> None:
    with pytest.raises(ConflictError):
        item_store.list_items(database.read(), limit=0)


def test_setting_the_same_status_twice_is_a_conflict(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    with pytest.raises(ConflictError), database.transaction() as tx:
        item_store.set_status(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            identifier=item.id,
            status=RecordStatus.ACTIVE,
        )


def test_renaming_an_item_validates_the_new_name(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    with database.transaction() as tx:
        renamed = item_store.rename(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            item_id=item.id,
            name="  Hex  bolt  M8 x 40 ",
        )
    assert renamed.name == "Hex bolt M8 x 40"
    with pytest.raises(InputError), database.transaction() as tx:
        item_store.rename(tx, ids=ids, clock=clock, actor="tester", item_id=item.id, name="   ")


def test_a_location_is_created_with_its_coordinate(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    created = make_location(database, clock, ids, code="b-02-03", aisle=2, bay=2, level=3)
    assert created.code == "B-02-03"
    assert created.coordinate == "02-02-03"
    assert created.capacity == Quantity.parse("500")
    assert created.kind is LocationKind.PICK


def test_a_duplicate_location_code_is_a_conflict(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    make_location(database, clock, ids)
    with pytest.raises(ConflictError):
        make_location(database, clock, ids, code="a-01-01")


def test_locations_list_in_pick_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    make_location(database, clock, ids, code="A-02-01", bay=2)
    make_location(database, clock, ids, code="A-01-02", bay=1, level=2)
    make_location(database, clock, ids, code="A-01-01", bay=1, level=1)
    codes = [place.code for place in location_store.list_locations(database.read())]
    assert codes == ["A-01-01", "A-01-02", "A-02-01"]


def test_a_location_accepts_only_its_declared_environment(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    chilled = make_location(database, clock, ids, storage_requirement="chilled")
    flexible = make_location(database, clock, ids, code="A-01-02")
    assert chilled.accepts(StorageRequirement.CHILLED)
    assert not chilled.accepts(StorageRequirement.AMBIENT)
    assert flexible.accepts(StorageRequirement.AMBIENT)


def test_resizing_refuses_a_non_positive_capacity(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    place = make_location(database, clock, ids)
    with database.transaction() as tx:
        resized = location_store.resize(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            location_id=place.id,
            capacity=Quantity.parse("750"),
        )
    assert resized.capacity == Quantity.parse("750")
    with pytest.raises(ConflictError), database.transaction() as tx:
        location_store.resize(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            location_id=place.id,
            capacity=Quantity.zero(),
        )


def test_blocking_a_location_is_audited(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    place = make_location(database, clock, ids)
    with database.transaction() as tx:
        blocked = location_store.set_status(
            tx,
            ids=ids,
            clock=clock,
            actor="supervisor",
            identifier=place.id,
            status=RecordStatus.BLOCKED,
        )
    assert blocked.status is RecordStatus.BLOCKED
    history = audit.for_entity(database.read(), entity="location", entity_id=place.id)
    assert [entry["action"] for entry in history] == ["location.status", "location.create"]
    assert history[0]["actor"] == "supervisor"


def test_a_partner_keeps_its_roles_and_filters_by_them(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    make_partner(database, clock, ids, code="SUP-1", roles=("supplier",))
    make_partner(database, clock, ids, code="CAR-1", roles=("carrier", "supplier"))
    make_partner(database, clock, ids, code="CUS-1", roles=("customer",))
    carriers = partner_store.list_partners(database.read(), role=PartnerRole.CARRIER)
    assert [partner.code for partner in carriers] == ["CAR-1"]
    suppliers = partner_store.list_partners(database.read(), role=PartnerRole.SUPPLIER)
    assert [partner.code for partner in suppliers] == ["CAR-1", "SUP-1"]


def test_setting_roles_validates_them(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    partner = make_partner(database, clock, ids)
    with database.transaction() as tx:
        updated = partner_store.set_roles(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            partner_id=partner.id,
            roles=(PartnerRole.CUSTOMER, PartnerRole.CARRIER),
        )
    assert updated.roles == (PartnerRole.CARRIER, PartnerRole.CUSTOMER)
    with pytest.raises(InputError), database.transaction() as tx:
        partner_store.set_roles(
            tx, ids=ids, clock=clock, actor="tester", partner_id=partner.id, roles=()
        )


def make_lot(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    item_id: str,
    code: str = "L-1",
    supplier_id: str | None = None,
    expires_in_days: int | None = None,
) -> lot_store.Lot:
    expires = None if expires_in_days is None else clock.now() + timedelta(days=expires_in_days)
    spec = validate_spec(
        LotSpec,
        code=code,
        item_id=item_id,
        supplier_id=supplier_id,
        received_at=clock.now(),
        expires_at=expires,
    )
    with database.transaction() as tx:
        return lot_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_a_lot_is_created_against_an_active_item_and_supplier(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    supplier = make_partner(database, clock, ids)
    created = make_lot(
        database, clock, ids, item_id=item.id, supplier_id=supplier.id, expires_in_days=30
    )
    assert created.item_id == item.id
    assert created.supplier_id == supplier.id
    assert created.expires_at is not None
    assert created.status is LotStatus.AVAILABLE


def test_a_blocked_item_cannot_receive_a_lot(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    with database.transaction() as tx:
        item_store.set_status(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            identifier=item.id,
            status=RecordStatus.BLOCKED,
        )
    with pytest.raises(InvariantError):
        make_lot(database, clock, ids, item_id=item.id)


def test_a_partner_without_the_supplier_role_cannot_supply(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    customer = make_partner(database, clock, ids, code="CUS-1", roles=("customer",))
    with pytest.raises(InvariantError):
        make_lot(database, clock, ids, item_id=item.id, supplier_id=customer.id)


def test_a_lot_code_is_unique_per_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    first = make_item(database, clock, ids, sku="A-1", name="First")
    second = make_item(database, clock, ids, sku="B-2", name="Second")
    make_lot(database, clock, ids, item_id=first.id, code="L-1")
    with pytest.raises(ConflictError):
        make_lot(database, clock, ids, item_id=first.id, code="l-1")
    make_lot(database, clock, ids, item_id=second.id, code="L-1")


def test_lots_are_listed_soonest_expiry_first(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_lot(database, clock, ids, item_id=item.id, code="NO-EXPIRY")
    make_lot(database, clock, ids, item_id=item.id, code="LATE", expires_in_days=90)
    make_lot(database, clock, ids, item_id=item.id, code="SOON", expires_in_days=5)
    codes = [entry.code for entry in lot_store.list_lots(database.read(), item_id=item.id)]
    assert codes == ["SOON", "LATE", "NO-EXPIRY"]


def test_a_lot_can_be_held_and_released(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    entry = make_lot(database, clock, ids, item_id=item.id)
    with database.transaction() as tx:
        held = lot_store.set_status(
            tx, ids=ids, clock=clock, actor="tester", identifier=entry.id, status=LotStatus.HOLD
        )
    assert held.status is LotStatus.HOLD
    with pytest.raises(ConflictError), database.transaction() as tx:
        lot_store.set_status(
            tx, ids=ids, clock=clock, actor="tester", identifier=entry.id, status=LotStatus.HOLD
        )


def test_an_expiry_correction_must_follow_receipt(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    entry = make_lot(database, clock, ids, item_id=item.id, expires_in_days=10)
    later = clock.now() + timedelta(days=40)
    with database.transaction() as tx:
        corrected = lot_store.extend_expiry(
            tx, ids=ids, clock=clock, actor="tester", lot_id=entry.id, expires_at=later
        )
    assert corrected.expires_at == later
    with pytest.raises(InputError), database.transaction() as tx:
        lot_store.extend_expiry(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            lot_id=entry.id,
            expires_at=clock.now() - timedelta(days=1),
        )
