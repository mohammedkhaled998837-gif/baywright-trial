"""Customer stock through the command line and on an upgraded warehouse."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from baywright.cli import context
from baywright.clock import FixedClock, SystemClock
from baywright.config import Config
from baywright.db.connection import Database
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.store import shortage
from tests.conftest import Invoke, seed_open_order

WINDOW = ("--from", "2026-03-01", "--to", "2026-03-02")


def _ok(invoke: Invoke, *args: str) -> str:
    result = invoke(*args)
    assert result.exit_code == 0, (args, result.stderr)
    return result.stdout


def _warehouse(invoke: Invoke) -> None:
    _ok(invoke, "init", "--timezone-offset-hours", "0")
    _ok(invoke, "item", "add", "--sku", "BOLT", "--name", "Bolt")
    for code, role in (("C1", "customer"), ("C2", "customer"), ("SUP", "supplier")):
        _ok(invoke, "partner", "add", "--code", code, "--name", code, "--role", role)
    for bay, code in enumerate(("R1", "R2", "STAGE"), 1):
        _ok(
            invoke,
            "location",
            "add",
            "--code",
            code,
            "--aisle",
            "1",
            "--bay",
            str(bay),
            "--level",
            "1",
            "--capacity",
            "500",
            "--kind",
            "pick" if bay < 3 else "staging",
        )


def _receive(invoke: Invoke, customer: str, units: str) -> None:
    number = f"DN-{customer}"
    _ok(invoke, "receipt", "add", "--number", number, "--supplier", "SUP", "--customer", customer)
    _ok(invoke, "receipt", "add-line", number, "--item", "BOLT", "--quantity", units, "--lot", "L1")
    _ok(invoke, "receipt", "post", number)
    _ok(
        invoke,
        "putaway",
        "place",
        "--item",
        "BOLT",
        "--lot",
        "L1",
        "--quantity",
        units,
        "--location",
        "R1",
    )


def _order(invoke: Invoke, number: str, customer: str, units: str, sku: str = "BOLT") -> None:
    _ok(invoke, "order", "add", "--number", number, "--customer", customer)
    _ok(invoke, "order", "add-line", number, "--item", sku, "--quantity", units)
    _ok(invoke, "order", "open", number)


def _ship(invoke: Invoke, number: str) -> None:
    for command in ("pick", "pack", "ship"):
        _ok(invoke, command, number)


def test_one_lot_two_owners_each_pays_only_their_storage(
    invoke: Invoke,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock.set(datetime(2026, 3, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(SystemClock, "now", lambda _self: clock.now())
    _warehouse(invoke)
    _receive(invoke, "C1", "12")
    _receive(invoke, "C2", "8")
    _ok(invoke, "billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", WINDOW[1])
    clock.set(datetime(2026, 3, 3, tzinfo=timezone.utc))
    run = json.loads(_ok(invoke, "--json", "billing", "run", *WINDOW))
    # 12 x 1 day x 0.05 = 0.60. 8 x 1 day x 0.05 = 0.40. Warehouse = 1.00.
    assert run["total"] == "1.00"
    assert len({charge["owner_id"] for charge in run["charges"]}) == 2
    for code, expected in (("C1", "0.60"), ("C2", "0.40")):
        invoice = json.loads(
            _ok(
                invoke,
                "--json",
                "invoice",
                "issue",
                "--customer",
                code,
                "--number",
                f"INV-{code}",
                *WINDOW,
            )
        )
        assert invoice["total"] == expected
        assert len(invoice["lines"]) == 1
    again = invoke("invoice", "issue", "--customer", "C2", "--number", "INV-3", *WINDOW)
    assert again.exit_code == 1
    assert "already invoiced" in again.stderr


def test_transfer_pick_and_ship_never_borrow_another_customers_lot(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "12")
    _receive(invoke, "C2", "8")
    move = (
        "stock",
        "move",
        "--from",
        "R1",
        "--to",
        "R2",
        "--item",
        "BOLT",
        "--lot",
        "L1",
        "--quantity",
        "8",
    )
    assert invoke(*move).exit_code == 1
    _ok(invoke, *move, "--customer", "C2")
    _order(invoke, "A", "C2", "9")
    assert invoke("pick", "A").exit_code == 1
    _order(invoke, "B", "C1", "12")
    _order(invoke, "C", "C2", "8")
    _ok(invoke, "pick", "B")
    _ship(invoke, "C")
    remaining = json.loads(_ok(invoke, "--json", "stock", "on-hand"))["stock"]
    assert [(row["owner"], row["quantity"]) for row in remaining] == [("C1", "12")]


def test_unassigned_stock_cannot_be_picked_or_invoiced(
    invoke: Invoke, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock.set(datetime(2026, 3, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(SystemClock, "now", lambda _self: clock.now())
    _warehouse(invoke)
    _ok(invoke, "receipt", "add", "--number", "DN", "--supplier", "SUP")
    _ok(invoke, "receipt", "add-line", "DN", "--item", "BOLT", "--quantity", "20")
    _ok(invoke, "receipt", "post", "DN")
    _ok(invoke, "putaway", "place", "--item", "BOLT", "--quantity", "20", "--location", "R1")
    _ok(invoke, "billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", WINDOW[1])
    clock.set(datetime(2026, 3, 3, tzinfo=timezone.utc))
    run = json.loads(_ok(invoke, "--json", "billing", "run", *WINDOW))
    # 20 x 1 day x 0.05 = 1.00 of unassigned storage. No customer owes it.
    assert run["total"] == "1.00"
    result = invoke("invoice", "issue", "--customer", "C1", "--number", "INV", *WINDOW)
    assert "nothing to invoice" in result.stderr, result.stdout
    assert result.exit_code == 1
    assert run["charges"][0]["owner_id"] is None
    assert "unassigned" in _ok(invoke, "billing", "show")
    _order(invoke, "A", "C1", "1")
    assert invoke("allocate", "A").exit_code == 1
    assert "unassigned" in _ok(invoke, "stock", "on-hand")


def test_reserve_240_refuses_300_and_cancellation_releases_once(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "240")
    _order(invoke, "A", "C1", "180")
    _order(invoke, "B", "C1", "120")
    _ok(invoke, "allocate", "A")
    _ok(invoke, "allocate", "A")
    refused = invoke("allocate", "B")
    assert refused.exit_code == 1
    assert "60 free" in refused.stdout
    assert "short 60" in refused.stdout
    assert invoke("pick", "B").exit_code == 1
    _ok(invoke, "order", "cancel", "A")
    assert invoke("order", "cancel", "A").exit_code == 1
    _ok(invoke, "allocate", "B")
    _order(invoke, "C", "C1", "120")
    _ok(invoke, "allocate", "C")
    _ship(invoke, "B")
    assert invoke("ship", "B").exit_code == 1
    _ship(invoke, "C")
    assert json.loads(_ok(invoke, "--json", "stock", "on-hand"))["count"] == 0


def test_other_order_sees_only_free_stock(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="60", stocked="80")
    _order(invoke, "SO-2", "CUS-1", "40", "MILK-1")
    _ok(invoke, "allocate", "SO-1")
    blocked = invoke("--json", "allocate", "SO-2")
    assert blocked.exit_code == 1
    plan = json.loads(blocked.stdout)
    assert plan["free"] == "20"
    assert plan["shortage"] == "20"


def test_direct_pick_remains_available_without_an_allocation(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="4", stocked="10")
    _ship(invoke, "SO-1")
    rows = json.loads(_ok(invoke, "--json", "stock", "on-hand"))["stock"]
    assert [r["quantity"] for r in rows] == ["6"]


def test_upgrade_keeps_unknown_stock_and_existing_invoice_lines(
    tmp_path: Path, clock: FixedClock
) -> None:
    path = tmp_path / "warehouse.db"
    with Database.open(path, create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS[:28])
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO item (id,sku,name,uom,handling_class,storage_requirement,status,"
                "created_at,updated_at) VALUES ('i','BOLT','Bolt','each','standard','ambient',"
                "'active','now','now')"
            )
            tx.execute(
                "INSERT INTO stock_move (id,occurred_at,kind,item_id,quantity_milli,reference_type,"
                "reference_id,created_at,updated_at) VALUES ('m','2026-03-01','receipt','i',"
                "20000,'receipt','r','now','now')"
            )
            # One legacy line of 1.00 = 100 cents on a 1.00 bill.
            tx.execute(
                "INSERT INTO invoice (id,number,period_start,period_end,currency,total_cents,"
                "issued_at,created_at,updated_at) VALUES ('v','OLD','2026-03-01','2026-03-02',"
                "'USD',100,'now','now','now')"
            )
            tx.execute(
                "INSERT INTO invoice_line VALUES ('line','v','storage','old',100,'now','now')"
            )
    with Database.open(path) as db:
        assert apply_migrations(db, clock=clock, migrations=MIGRATIONS) == [29, 30, 31, 32]
        assert apply_migrations(db, clock=clock, migrations=MIGRATIONS) == []
        tx = db.read()
        assert tx.count("PRAGMA foreign_keys") == 1
        assert tx.query_all("PRAGMA foreign_key_check") == []
        assert tx.count("SELECT amount_cents FROM invoice_line WHERE invoice_id='v'") == 100
        assert tx.count("SELECT quantity_milli FROM stock_on_hand WHERE owner_id IS NULL") == 20_000


def test_wave_keeps_a_later_orders_reservation(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke, ordered="2", stocked="10")
    _order(invoke, "SO-2", "CUS-1", "10", "MILK-1")
    _ok(invoke, "allocate", "SO-2")
    wave = json.loads(_ok(invoke, "--json", "wave", "plan", "--order", "SO-1", "--order", "SO-2"))
    assert wave["shortage"] == "2"
    assert wave["stops"][0]["orders"] == ["SO-2"]
    assert [order.number for order in shortage.short_orders(database.read())] == ["SO-1"]
    _ok(invoke, "pick", "SO-2")


def test_handling_follows_receipt_and_shipping_customers(
    invoke: Invoke, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock.set(datetime(2026, 3, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(SystemClock, "now", lambda _self: clock.now())
    _warehouse(invoke)
    _receive(invoke, "C1", "12")
    _receive(invoke, "C2", "8")
    _order(invoke, "A", "C2", "4")
    _ship(invoke, "A")
    for kind, rate in (("receipt", "0.25"), ("shipment", "0.50")):
        _ok(invoke, "handling", "rate", "set", "--kind", kind, "--rate", rate, "--from", WINDOW[1])
    clock.set(datetime(2026, 3, 3, tzinfo=timezone.utc))
    run = json.loads(_ok(invoke, "--json", "handling", "run", *WINDOW))
    # C1 pays 12 x 0.25 = 3.00. C2 pays 8 x 0.25 + 4 x 0.50 = 4.00. Together 7.00.
    assert run["total"] == "7.00"
    for code, expected in (("C1", "3.00"), ("C2", "4.00")):
        bill = json.loads(
            _ok(
                invoke,
                "--json",
                "invoice",
                "issue",
                "--customer",
                code,
                "--number",
                f"I-{code}",
                *WINDOW,
            )
        )
        assert bill["total"] == expected


def test_cli_upgrade_recognises_only_stock_still_staged_for_a_known_order(
    invoke: Invoke, config: Config, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    config.ensure_directories()
    with Database.open(config.database_path, create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS[:28])
    # The desk below still runs the older program. Today's refuses this book until migrate.
    monkeypatch.setattr(context, "REQUIRED_VERSION", 28)
    _ok(invoke, "item", "add", "--sku", "BOLT", "--name", "Bolt")
    _ok(invoke, "partner", "add", "--code", "C1", "--name", "C1", "--role", "customer")
    _ok(
        invoke,
        "location",
        "add",
        "--code",
        "STAGE",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--kind",
        "staging",
        "--capacity",
        "30",
    )
    _order(invoke, "SO", "C1", "3")
    with Database.open(config.database_path) as db, db.transaction() as tx:
        tx.execute("UPDATE outbound_order SET status = 'picked' WHERE number = 'SO'")
        tx.execute(
            "INSERT INTO stock_move (id,occurred_at,kind,item_id,location_id,quantity_milli,"
            "reference_type,reference_id,created_at,updated_at) "
            "SELECT 'pick',o.created_at,'pick',i.id,l.id,3000,'order',o.id,"
            "o.created_at,o.updated_at "
            "FROM item i, location l, outbound_order o"
        )
        tx.execute(
            "INSERT INTO stock_move (id,occurred_at,kind,item_id,quantity_milli,"
            "reference_type,reference_id,created_at,updated_at) "
            "SELECT 'dock',created_at,'receipt',id,7000,'receipt','r',"
            "created_at,updated_at FROM item"
        )
        # 3 units for 1 day at 0.05 = 0.15. A historic shelf charge has no order link.
        tx.execute(
            "INSERT INTO storage_charge "
            "SELECT 'fee','2026-03-01','2026-03-02',1,l.id,i.id,NULL,3000,5,'USD',15,"
            "i.created_at,i.updated_at FROM item i, location l"
        )
    monkeypatch.setattr(context, "REQUIRED_VERSION", 32)
    upgrade = json.loads(_ok(invoke, "--json", "migrate"))
    assert (upgrade["before"], upgrade["after"], upgrade["applied"]) == (28, 32, [29, 30, 31, 32])
    assert json.loads(_ok(invoke, "--json", "migrate"))["applied"] == []
    rows = json.loads(_ok(invoke, "--json", "stock", "on-hand"))["stock"]
    assert {row["owner"]: row["quantity"] for row in rows} == {"C1": "3", "unassigned": "7"}
    assert "unassigned" in _ok(invoke, "billing", "show")
    refused = invoke("invoice", "issue", "--number", "INV", "--customer", "C1", *WINDOW)
    assert "nothing to invoice" in refused.stderr
    _ok(invoke, "pack", "SO")
    _ok(invoke, "ship", "SO")
    stock = json.loads(_ok(invoke, "--json", "stock", "on-hand"))["stock"]
    assert [(row["owner"], row["quantity"]) for row in stock] == [("unassigned", "7")]


def test_only_unreserved_stock_can_move_or_be_written_off(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    _order(invoke, "A", "C1", "8")
    _order(invoke, "B", "C1", "3")
    _ok(invoke, "allocate", "A")
    assert invoke("allocate", "B").exit_code == 1
    sku = ("--item", "BOLT", "--lot", "L1")
    move = ("stock", "move", *sku, "--from", "R1", "--to", "R2", "--quantity")
    loss = ("stock", "write-off", *sku, "--location", "R1", "--reason", "broken", "--quantity")
    for args in (move, loss):
        blocked = invoke(*args, "3")
        assert blocked.exit_code == 1
        assert "2 free" in blocked.stderr
    # The refused order took none of the 2 free units. Move one and write off one.
    _ok(invoke, *move, "1")
    _ok(invoke, *loss, "1")
    _ship(invoke, "A")
    rows = json.loads(_ok(invoke, "--json", "stock", "on-hand"))["stock"]
    assert [(row["owner"], row["quantity"]) for row in rows] == [("C1", "1")]
