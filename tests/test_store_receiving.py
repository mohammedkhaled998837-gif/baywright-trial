"""The receiving document and the stock ledger behind it."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import MoveKind, PartnerRole, ReceiptStatus
from baywright.spec.item import ItemSpec
from baywright.spec.partner import PartnerSpec
from baywright.spec.receipt import ReceiptSpec
from baywright.store import items as item_store
from baywright.store import partners as partner_store
from baywright.store import receiving, stock

EXPIRY = datetime(2027, 1, 15, tzinfo=timezone.utc)


@pytest.fixture
def supplier(database: Database, clock: FixedClock, ids: CounterIdFactory) -> str:
    spec = validate_spec(
        PartnerSpec, code="SUP-1", name="Nile Dairy", roles=(PartnerRole.SUPPLIER,)
    )
    with database.transaction() as tx:
        return partner_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


@pytest.fixture
def bolt(database: Database, clock: FixedClock, ids: CounterIdFactory) -> str:
    spec = validate_spec(ItemSpec, sku="BOLT-M8", name="Hex bolt M8")
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


@pytest.fixture
def milk(database: Database, clock: FixedClock, ids: CounterIdFactory) -> str:
    spec = validate_spec(ItemSpec, sku="MILK-1", name="Milk 1L", shelf_life_days=10)
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def open_receipt(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    supplier_id: str,
    *,
    number: str = "DN-1001",
) -> receiving.Receipt:
    spec = validate_spec(ReceiptSpec, number=number, supplier_id=supplier_id)
    with database.transaction() as tx:
        return receiving.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def add_line(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    receipt_id: str,
    item_id: str,
    *,
    quantity: str = "12",
    lot_code: str | None = None,
    expires_at: datetime | None = None,
) -> receiving.ReceiptLine:
    with database.transaction() as tx:
        return receiving.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            receipt_id=receipt_id,
            item_sku=item_store.require(tx, item_id).sku,
            quantity_milli=Quantity.parse(quantity).milli,
            lot_code=lot_code,
            expires_at=expires_at,
        )


def test_a_receipt_opens_as_a_draft(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    assert receipt.status is ReceiptStatus.DRAFT
    assert receipt.is_open
    assert receipt.posted_at is None


def test_a_receipt_number_cannot_be_reused(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str
) -> None:
    open_receipt(database, clock, ids, supplier)
    with pytest.raises(ConflictError):
        open_receipt(database, clock, ids, supplier)


def test_a_receipt_needs_a_known_supplier(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    spec = validate_spec(ReceiptSpec, number="DN-1", supplier_id="prt_missing")
    with database.transaction() as tx, pytest.raises(NotFoundError):
        receiving.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_lines_are_numbered_in_the_order_they_arrive(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, bolt: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    first = add_line(database, clock, ids, receipt.id, bolt)
    second = add_line(database, clock, ids, receipt.id, bolt, quantity="3")
    assert (first.line_no, second.line_no) == (1, 2)
    assert second.quantity.milli == 3000


def test_a_perishable_item_needs_an_expiry_on_the_line(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, milk: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    with pytest.raises(ConflictError):
        add_line(database, clock, ids, receipt.id, milk)
    line = add_line(database, clock, ids, receipt.id, milk, lot_code="L-1", expires_at=EXPIRY)
    assert line.expires_at == EXPIRY


def post(
    database: Database, clock: FixedClock, ids: CounterIdFactory, receipt_id: str
) -> receiving.Receipt:
    """Post one receipt through the store, as the command line does."""
    with database.transaction() as tx:
        return receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=receipt_id)


def test_posting_writes_one_move_per_line(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, bolt: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    add_line(database, clock, ids, receipt.id, bolt, quantity="12")
    add_line(database, clock, ids, receipt.id, bolt, quantity="8")
    with database.transaction() as tx:
        posted = receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=receipt.id)
    assert posted.status is ReceiptStatus.POSTED
    assert posted.posted_at is not None
    with database.transaction() as tx:
        moves = stock.moves_for(tx, reference_type="receipt", reference_id=receipt.id)
    assert [move.quantity.milli for move in moves] == [12000, 8000]
    assert all(move.kind is MoveKind.RECEIPT for move in moves)
    assert all(move.location_id is None for move in moves)


def test_posted_stock_is_on_hand_but_not_yet_placed(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, bolt: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    add_line(database, clock, ids, receipt.id, bolt, quantity="20")
    post(database, clock, ids, receipt.id)
    with database.transaction() as tx:
        held = stock.on_hand(tx, item_id=bolt)
    assert len(held) == 1
    assert held[0].quantity.milli == 20000
    assert not held[0].is_placed
    with database.transaction() as tx:
        assert stock.quantity_of(tx, item_id=bolt).milli == 20000


def test_posting_twice_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, bolt: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    add_line(database, clock, ids, receipt.id, bolt)
    post(database, clock, ids, receipt.id)
    with database.transaction() as tx, pytest.raises(ConflictError):
        receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=receipt.id)


def test_an_empty_receipt_cannot_be_posted(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    with database.transaction() as tx, pytest.raises(ConflictError):
        receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=receipt.id)


def test_a_posted_receipt_takes_no_more_lines(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, bolt: str
) -> None:
    receipt = open_receipt(database, clock, ids, supplier)
    add_line(database, clock, ids, receipt.id, bolt)
    post(database, clock, ids, receipt.id)
    with pytest.raises(ConflictError):
        add_line(database, clock, ids, receipt.id, bolt)


def test_a_lot_is_created_on_posting_and_reused_by_the_next_receipt(
    database: Database, clock: FixedClock, ids: CounterIdFactory, supplier: str, milk: str
) -> None:
    first = open_receipt(database, clock, ids, supplier, number="DN-1")
    add_line(database, clock, ids, first.id, milk, lot_code="L-77", expires_at=EXPIRY)
    with database.transaction() as tx:
        receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=first.id)
    second = open_receipt(database, clock, ids, supplier, number="DN-2")
    add_line(database, clock, ids, second.id, milk, lot_code="L-77", expires_at=EXPIRY)
    with database.transaction() as tx:
        receiving.post(tx, ids=ids, clock=clock, actor="tester", receipt_id=second.id)
    with database.transaction() as tx:
        held = stock.on_hand(tx, item_id=milk)
    assert len(held) == 1
    assert held[0].quantity.milli == 24000


def test_a_negative_move_takes_stock_out(
    database: Database, clock: FixedClock, ids: CounterIdFactory, bolt: str
) -> None:
    with database.transaction() as tx:
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.ADJUSTMENT,
                item_id=bolt,
                quantity=Quantity.parse("5"),
                reference_type="adjustment",
                reference_id="adj-1",
            ),
        )
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.ADJUSTMENT,
                item_id=bolt,
                quantity=Quantity.parse("-2"),
                reference_type="adjustment",
                reference_id="adj-1",
            ),
        )
    with database.transaction() as tx:
        assert stock.quantity_of(tx, item_id=bolt).milli == 3000


def test_a_move_that_changes_nothing_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory, bolt: str
) -> None:
    with database.transaction() as tx, pytest.raises(ConflictError):
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.ADJUSTMENT,
                item_id=bolt,
                quantity=Quantity.parse("0"),
                reference_type="adjustment",
                reference_id="adj-1",
            ),
        )
