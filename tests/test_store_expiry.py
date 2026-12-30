"""The expiry report: what falls inside the window, what has already passed."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.store import expiry
from tests.test_store_allocation import make_item, make_location, make_lot, stock_at

NOW = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def shelved(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str,
    expires_in_days: int,
    quantity: str = "10",
    place: str | None = None,
    sku: str = "MILK-1",
) -> tuple[str, str]:
    """An item and one lot of it on a shelf, expiring a chosen number of days from now."""
    item = make_item(database, clock, ids, sku=sku)
    location = place or make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(
        database,
        clock,
        ids,
        item,
        code=code,
        received_days_ago=5,
        expires_in_days=expires_in_days,
    )
    stock_at(
        database, clock, ids, item_id=item, lot_id=lot, location_id=location, quantity=quantity
    )
    return item, lot


def read(
    database: Database,
    *,
    days: int = 30,
    item_id: str | None = None,
    location_id: str | None = None,
) -> list[expiry.ExpiringStock]:
    with database.transaction() as tx:
        return expiry.expiring(tx, now=NOW, days=days, item_id=item_id, location_id=location_id)


def test_a_lot_inside_the_window_is_reported_with_its_days_left(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot = shelved(database, clock, ids, code="L-1", expires_in_days=10)
    rows = read(database)
    assert len(rows) == 1
    assert rows[0].item_id == item
    assert rows[0].lot_id == lot
    assert rows[0].item_sku == "MILK-1"
    assert rows[0].lot_code == "L-1"
    assert rows[0].location_code == "A-01-01"
    assert rows[0].quantity.milli == 10_000
    assert rows[0].days_left == 10
    assert not rows[0].is_expired


def test_a_lot_outside_the_window_is_not_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    shelved(database, clock, ids, code="L-1", expires_in_days=90)
    assert read(database, days=30) == []
    assert len(read(database, days=120)) == 1


def test_an_expired_lot_is_reported_with_a_negative_day_count(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    shelved(database, clock, ids, code="L-1", expires_in_days=-3)
    rows = read(database)
    assert len(rows) == 1
    assert rows[0].days_left == -3
    assert rows[0].is_expired
    assert expiry.expired_count(rows) == 1


def test_stock_with_no_lot_is_not_in_the_report(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    stock_at(database, clock, ids, item_id=item, lot_id=None, location_id=place, quantity="4")
    assert read(database) == []


def test_the_report_narrows_to_one_item_and_one_location(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    first, _ = shelved(database, clock, ids, code="L-1", expires_in_days=5)
    second_place = make_location(database, clock, ids, code="A-01-02")
    second, _ = shelved(
        database,
        clock,
        ids,
        code="L-2",
        expires_in_days=6,
        place=second_place,
        sku="BREAD-1",
    )
    assert [row.item_id for row in read(database, item_id=first)] == [first]
    assert [row.item_id for row in read(database, location_id=second_place)] == [second]


def test_the_report_totals_the_stock_it_covers(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    shelved(database, clock, ids, code="L-1", expires_in_days=5, quantity="10")
    other_place = make_location(database, clock, ids, code="A-01-02")
    shelved(
        database,
        clock,
        ids,
        code="L-2",
        expires_in_days=7,
        quantity="2.5",
        place=other_place,
        sku="BREAD-1",
    )
    rows = read(database)
    assert len(rows) == 2
    assert expiry.total_of(rows) == Quantity.parse("12.5")


def test_the_soonest_lot_comes_first(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    shelved(database, clock, ids, code="LATE", expires_in_days=20)
    other_place = make_location(database, clock, ids, code="A-01-02")
    shelved(
        database,
        clock,
        ids,
        code="SOON",
        expires_in_days=2,
        place=other_place,
        sku="BREAD-1",
    )
    rows = read(database)
    assert [row.lot_code for row in rows] == ["SOON", "LATE"]
    assert rows[0].expires_at - NOW <= timedelta(days=2, seconds=1)
