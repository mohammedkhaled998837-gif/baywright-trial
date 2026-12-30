"""Storage billing: quantity-days over a period, priced by the tariff in force."""

from __future__ import annotations

from datetime import date, datetime, time, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.ids import CounterIdFactory
from baywright.money import Money
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.billing import StorageRateSpec
from baywright.spec.enums import LocationKind, MoveKind
from baywright.store import billing, stock
from baywright.store import warehouse as warehouse_store
from baywright.store.tiers import price_of, tiers_of
from tests.test_store_allocation import make_item, make_location, make_lot

RATE = 5
PERIOD_START = date(2026, 3, 1)
PERIOD_END = date(2026, 3, 11)


def set_rate(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    kind: LocationKind = LocationKind.PICK,
    cents: int = RATE,
    effective_from: date = PERIOD_START,
) -> billing.StorageRate:
    spec = validate_spec(
        StorageRateSpec,
        location_kind=kind,
        cents_per_unit_day=cents,
        currency="USD",
        effective_from=effective_from,
    )
    with database.transaction() as tx:
        return billing.set_rate(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def place(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    item_id: str,
    lot_id: str | None,
    location_id: str | None,
    quantity: str,
    at: datetime,
    kind: MoveKind = MoveKind.RECEIPT,
) -> None:
    """Write one ledger move at a chosen instant, which is what billing reads."""
    clock.set(at)
    with database.transaction() as tx:
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=kind,
                item_id=item_id,
                quantity=Quantity.parse(quantity),
                reference_type="receipt",
                reference_id="rcp_1",
                lot_id=lot_id,
                location_id=location_id,
            ),
        )


def run_period(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    start: date = PERIOD_START,
    end: date = PERIOD_END,
) -> list[billing.StorageCharge]:
    # A period is billed once it is over, so the clock stands on its last day.
    clock.set(datetime.combine(end, time(12), tzinfo=timezone.utc))
    with database.transaction() as tx:
        return billing.run(
            tx, ids=ids, clock=clock, actor="tester", period_start=start, period_end=end
        )


def shelf(database: Database, clock: FixedClock, ids: CounterIdFactory) -> tuple[str, str, str]:
    """An item, a lot and a pick location, which every billing test starts from."""
    item = make_item(database, clock, ids)
    place_id = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=60)
    return item, lot, place_id


def test_a_rate_is_stored_and_read_back(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    rate = set_rate(database, clock, ids)
    with database.transaction() as tx:
        found = billing.rate_on(tx, LocationKind.PICK, PERIOD_START)
    assert found is not None
    assert found.id == rate.id
    assert found.cents_per_unit_day == RATE
    assert found.currency == "USD"


def test_the_rate_in_force_on_the_first_day_prices_the_period(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    set_rate(database, clock, ids, cents=5, effective_from=date(2026, 2, 1))
    later = set_rate(database, clock, ids, cents=9, effective_from=date(2026, 3, 5))
    with database.transaction() as tx:
        found = billing.rate_on(tx, LocationKind.PICK, PERIOD_START)
    assert found is not None
    assert found.cents_per_unit_day == 5
    with database.transaction() as tx:
        after = billing.rate_on(tx, LocationKind.PICK, date(2026, 3, 5))
    assert after is not None
    assert after.id == later.id


def test_a_second_rate_for_the_same_day_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    set_rate(database, clock, ids)
    spec = validate_spec(
        StorageRateSpec,
        location_kind=LocationKind.PICK,
        cents_per_unit_day=7,
        currency="USD",
        effective_from=PERIOD_START,
    )
    with database.transaction() as tx, pytest.raises(ConflictError):
        billing.set_rate(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_stock_held_for_the_whole_period_is_billed_for_every_day(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    issued = run_period(database, clock, ids)
    assert len(issued) == 1
    assert issued[0].days == 10
    assert issued[0].quantity_days_milli == 100_000
    assert issued[0].amount.cents == 500
    assert issued[0].amount.format() == "5.00"


def test_stock_that_arrives_mid_period_counts_from_its_arrival(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 6, tzinfo=timezone.utc),
    )
    issued = run_period(database, clock, ids)
    assert len(issued) == 1
    assert issued[0].quantity_days_milli == 50_000
    assert issued[0].amount.cents == 250


def test_stock_that_leaves_stops_accruing(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="-10",
        at=datetime(2026, 3, 6, tzinfo=timezone.utc),
        kind=MoveKind.SHIPMENT,
    )
    issued = run_period(database, clock, ids)
    assert len(issued) == 1
    assert issued[0].quantity_days_milli == 50_000


def test_stock_on_the_dock_is_not_billed(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, _ = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=None,
        quantity="10",
        at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    assert run_period(database, clock, ids) == []


def test_a_location_kind_with_no_rate_is_not_billed(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids, kind=LocationKind.STAGING)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    assert run_period(database, clock, ids) == []


def test_the_same_period_cannot_be_billed_twice(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    run_period(database, clock, ids)
    with pytest.raises(ConflictError):
        run_period(database, clock, ids)


def test_a_period_that_ends_before_it_starts_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(ConflictError):
        run_period(database, clock, ids, start=PERIOD_END, end=PERIOD_START)


def test_the_total_sums_the_issued_charges(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place_id = shelf(database, clock, ids)
    other = make_location(database, clock, ids, code="A-01-02")
    set_rate(database, clock, ids)
    for where in (place_id, other):
        place(
            database,
            clock,
            ids,
            item_id=item,
            lot_id=lot,
            location_id=where,
            quantity="10",
            at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        )
    issued = run_period(database, clock, ids)
    assert len(issued) == 2
    assert billing.total_of(issued) == Money(1000)
    assert billing.total_of([]) == Money(0)


def test_a_period_that_overlaps_a_billed_one_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """Two periods that share days would bill those days twice."""
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 2, 28, 12, tzinfo=timezone.utc),
    )
    run_period(database, clock, ids, start=date(2026, 3, 1), end=date(2026, 3, 11))
    with pytest.raises(ConflictError) as refused:
        run_period(database, clock, ids, start=date(2026, 3, 5), end=date(2026, 3, 15))
    assert "already billed" in str(refused.value)


def test_a_period_that_has_not_ended_cannot_be_billed(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """A bill for days the warehouse has not held stock through is not a bill."""
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="10",
        at=datetime(2026, 3, 1, 8, tzinfo=timezone.utc),
    )
    clock.set(datetime(2026, 3, 4, 12, tzinfo=timezone.utc))
    with database.transaction() as tx, pytest.raises(ConflictError) as refused:
        billing.run(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 11),
        )
    assert "cannot be billed before it ends" in str(refused.value)


def test_a_day_starts_at_the_warehouse_offset(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The offset moves the day boundary, so a late move is billed for 23 hours."""
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids)
    with database.transaction() as tx:
        warehouse_store.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            code="CAI",
            name="Cairo",
            timezone_offset_hours=3,
        )
    place(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place_id,
        quantity="1",
        at=datetime(2026, 2, 28, 22, tzinfo=timezone.utc),
    )
    charges = run_period(database, clock, ids, start=date(2026, 3, 1), end=date(2026, 3, 2))
    assert len(charges) == 1
    # 22:00 UTC is 01:00 local on 1 March, so the unit is held for 23 hours.
    assert charges[0].quantity_days_milli == 958


def test_a_tiered_tariff_prices_each_block_separately(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The first block pays its own price, the rest pays the block it falls in."""
    item, lot, place_id = shelf(database, clock, ids)
    set_rate(database, clock, ids, cents=10)
    with database.transaction() as tx:
        billing.set_tier(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            kind=LocationKind.PICK,
            effective_from=PERIOD_START,
            up_to=Quantity.parse("100"),
            cents_per_unit_day=5,
        )
        billing.set_tier(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            kind=LocationKind.PICK,
            effective_from=PERIOD_START,
            up_to=None,
            cents_per_unit_day=10,
        )
        rate = billing.rate_on(tx, LocationKind.PICK, PERIOD_START)
        assert rate is not None
        tiers = tiers_of(tx, rate.id)
        # 150 unit-days: the first 100 at 5 cents, the last 50 at 10 cents.
        priced = price_of(
            quantity_days_milli=150_000,
            cents_per_unit_day=rate.cents_per_unit_day,
            tiers=tiers,
        )
    assert len(tiers) == 2
    assert priced.cents == 1000
