"""Features used together: the numbers one report shows have to close in the next.

Each test here runs two or three features in one scenario and then checks that the
ledger, the count, the shipment, the bill and the expiry report agree. A defect
that only appears when features meet - a correction the bill ignores, a cancelled
order that still allocates - shows up here and nowhere else.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.billing import StorageRateSpec
from baywright.spec.count import CountSpec
from baywright.spec.enums import LocationKind, MoveKind
from baywright.store import billing, counting, stock
from tests.conftest import Invoke, seed_open_order
from tests.test_store_allocation import make_item, make_location, make_lot, stock_at

TODAY = datetime.now(tz=timezone.utc).date()
DAY_ONE = datetime(2026, 3, 1, tzinfo=timezone.utc)


def test_a_count_correction_is_priced_by_the_bill(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    clock.set(DAY_ONE)
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=60)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=place, quantity="10")
    with database.transaction() as tx:
        billing.set_rate(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(
                StorageRateSpec,
                location_kind=LocationKind.PICK,
                cents_per_unit_day=5,
                currency="USD",
                effective_from=date(2026, 3, 1),
            ),
        )
    clock.set(datetime(2026, 3, 6, tzinfo=timezone.utc))
    with database.transaction() as tx:
        count = counting.open_count(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(CountSpec, number="CNT-1", location_id=place),
        )
        counting.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            count_id=count.id,
            item_sku="MILK-1",
            lot_code="L-1",
            counted_milli=Quantity.parse("8").milli,
        )
        counting.post(tx, ids=ids, clock=clock, actor="tester", count_id=count.id)
    # The bill is issued once the period is over.
    clock.set(datetime(2026, 3, 11, 12, tzinfo=timezone.utc))
    with database.transaction() as tx:
        issued = billing.run(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 11),
        )
        held = stock.quantity_of(tx, item_id=item, lot_id=lot, location_id=place)
    assert held.milli == 8000
    assert len(issued) == 1
    # Ten units for five days, then eight units for five days: 90 unit-days.
    assert issued[0].quantity_days_milli == 90_000
    assert issued[0].amount.cents == 450


def test_the_shelf_the_count_the_shipment_and_the_bill_agree(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "9")
    invoke("count", "post", "CNT-1")
    counted = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert sum(float(entry["quantity"]) for entry in counted["stock"]) == 9
    assert invoke("allocate", "SO-1").exit_code == 0
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    left = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    on_hand = sum((float(entry["quantity"]) for entry in left["stock"]), start=0.0)
    assert on_hand == 5
    expiring = json.loads(invoke("--json", "expiry", "report", "--days", "30").stdout)
    assert expiring["count"] == 1
    assert float(expiring["quantity"]) == on_hand
    invoke(
        "billing",
        "rate",
        "set",
        "--kind",
        "pick",
        "--rate",
        "1.00",
        "--from",
        (TODAY - timedelta(days=1)).isoformat(),
    )
    billed = json.loads(
        invoke(
            "--json",
            "billing",
            "run",
            "--from",
            (TODAY - timedelta(days=1)).isoformat(),
            "--to",
            (TODAY + timedelta(days=1)).isoformat(),
        ).stdout
    )
    assert billed["count"] == 1
    charge = billed["charges"][0]
    # Money rounds half up, so the expected figure is computed the same way: a
    # plain round() would disagree with the ledger on an exact half cent.
    expected = (Decimal(charge["quantity_days"]) * Decimal("1.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    assert Decimal(charge["amount"]) == expected
    # Four units shipped, five on the shelf: the nine the count certified.
    assert on_hand + 4 == 9


def test_a_cancelled_order_cannot_be_allocated_picked_or_shipped(invoke: Invoke) -> None:
    seed_open_order(invoke)
    assert invoke("order", "cancel", "SO-1").exit_code == 0
    allocated = invoke("allocate", "SO-1")
    assert allocated.exit_code == 1
    assert "allocation needs an order that is open" in allocated.stderr
    picked = invoke("pick", "SO-1")
    assert picked.exit_code == 1
    assert "picking needs an order that is open" in picked.stderr
    shipped = invoke("ship", "SO-1")
    assert shipped.exit_code == 1
    assert "shipping needs an order that is picked" in shipped.stderr


def test_a_picked_order_cannot_be_cancelled(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    result = invoke("order", "cancel", "SO-1")
    assert result.exit_code == 1
    assert "only a draft or open order can be cancelled" in result.stderr
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["count"] == 1


def test_a_draft_order_cannot_be_allocated(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "1")
    result = invoke("allocate", "SO-2")
    assert result.exit_code == 1
    assert "allocation needs an order that is open" in result.stderr


def test_a_count_corrects_against_the_ledger_not_the_snapshot(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """A movement during the count must not be counted a second time by the correction."""
    clock.set(DAY_ONE)
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=60)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=place, quantity="10")
    with database.transaction() as tx:
        count = counting.open_count(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(CountSpec, number="CNT-1", location_id=place),
        )
    # Four units leave the shelf while somebody is walking it.
    with database.transaction() as tx:
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.PICK,
                item_id=item,
                quantity=Quantity.parse("-4"),
                reference_type="order",
                reference_id="SO-1",
                lot_id=lot,
                location_id=place,
            ),
        )
    with database.transaction() as tx:
        counting.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            count_id=count.id,
            item_sku="MILK-1",
            lot_code="L-1",
            counted_milli=Quantity.parse("6").milli,
        )
        counting.post(tx, ids=ids, clock=clock, actor="tester", count_id=count.id)
        held = stock.quantity_of(tx, item_id=item, lot_id=lot, location_id=place)
        corrections, _ = counting.posted_totals(tx, count.id)
    # The counter found six and the ledger already said six: nothing to correct.
    assert held.milli == 6000
    assert corrections == 0
