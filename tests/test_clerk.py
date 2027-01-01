"""End-to-end corrections in a warehouse with shared shelves."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from baywright.clock import FixedClock
from baywright.config import Config
from baywright.db.connection import Database
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.store import balance, invoicing
from tests.conftest import Invoke, seed_open_order
from tests.test_billing_repairs import result
from tests.test_every_command_smoke import leaf_commands
from tests.test_owned_stock import _ok, _order, _receive, _ship, _warehouse

MARCH = ("--from", "2027-03-01", "--to", "2027-04-01")
BOLT = ("--item", "BOLT", "--lot", "L1")


def day(clock: FixedClock, month: int, number: int) -> None:
    clock.set(datetime(2027, month, number, tzinfo=timezone.utc))


def rate(invoke: Invoke, kind: str, price: str, start: str = MARCH[1]) -> None:
    command = "handling" if kind in {"receipt", "shipment"} else "billing"
    _ok(invoke, command, "rate", "set", "--kind", kind, "--rate", price, "--from", start)


def bill(invoke: Invoke, number: str, *args: str, customer: str = "C1") -> dict[str, Any]:
    return result(
        invoke, "invoice", "issue", "--number", number, "--customer", customer, *MARCH, *args
    )


def snapshot(invoke: Invoke, day: str, *, issued: bool = True) -> dict[str, str]:
    extra = {
        "partner credit-file": ("C1",),
        "lot show": ("L1",),
        "stock expiry": ("BOLT",),
        "invoice letter": ("I",),
        "invoice late-fees": ("--rate", "1"),
        "invoice write-off-candidates": ("--older-than", "5", "--reason", "old"),
    }
    pages = {}
    for name, command in leaf_commands():
        if not any(param.name == "as_of" for param in command.params):
            continue
        args = ("--json", *name.split(), *extra.get(name, ()), "--as-of", day)
        if name == "invoice letter" and not issued:
            response = invoke(*args)
            assert "no invoice has that number" in response.stderr
            pages[name] = response.stderr
        else:
            pages[name] = _ok(invoke, *args)
    assert len(pages) >= 55
    return pages


def test_correct_empty_stretch(invoke: Invoke, desk_clock: FixedClock) -> None:
    day(desk_clock, 2, 28)
    _warehouse(invoke)
    _receive(invoke, "C1", "100")
    rate(invoke, "pick", "0.20")
    day(desk_clock, 3, 11)
    _order(invoke, "SO", "C1", "100")
    _ship(invoke, "SO")
    day(desk_clock, 4, 1)
    run = result(invoke, "billing", "run", *MARCH)
    # 100 * 10 days * 0.20 = 200. 99 * 10 days * 0.20 = 198.
    assert run["total"] == "200.00"
    bill(invoke, "I")
    before = snapshot(invoke, "2027-04-01")
    day(desk_clock, 4, 2)
    cmd = ("billing", "correct", run["charges"][0]["id"])
    refusal = invoke(*cmd, "--quantity", "99", "--reason", "recount").stderr
    fix = (*cmd, "--by", "-1", "--reason", "recount")
    assert "bay " + " ".join(fix) in refusal
    assert "2027-03-11" in refusal
    assert ": 100" in refusal
    assert ": 0" in refusal
    assert result(invoke, *fix)["after"] == "198.00"
    for by, expected in [("-110", "0.00"), ("1", "202.00"), ("0", "200.00")]:
        assert result(invoke, *cmd, "--by", by, "--reason", "recount")["after"] == expected
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "200.00"
    assert snapshot(invoke, "2027-04-01") == before


def test_a_count_on_rising_stock_gets_no_ready_number(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    _receive(invoke, "C1", "100")
    rate(invoke, "pick", "0.10")
    day(desk_clock, 3, 11)
    _ok(invoke, "count", "open", "--number", "K", "--location", "R1")
    _ok(invoke, "count", "record", "K", *BOLT, "--counted", "160")
    _ok(invoke, "count", "post", "K")
    day(desk_clock, 4, 1)
    # 100 * 10 days * 0.10 + 160 * 21 days * 0.10 = 100 + 336.
    charge = result(invoke, "billing", "run", *MARCH)["charges"][0]
    assert charge["amount"] == "436.00"
    cmd = ("billing", "correct", charge["id"])
    refusal = invoke(*cmd, "--quantity", "150", "--reason", "recount").stderr
    assert ": 100" in refusal
    assert ": 160" in refusal
    assert "counted quantity minus" in refusal
    assert "bay " + " ".join((*cmd, "--by", "DIFFERENCE", "--reason", "recount")) in refusal
    # 150 were counted where the book says 160. Ten fewer on all 31 days: 31.00 less.
    assert result(invoke, *cmd, "--by", "-10", "--reason", "recount")["after"] == "405.00"


def stock_at(invoke: Invoke, place: str) -> dict[str, str]:
    rows = result(invoke, "stock", "on-hand", "--location", place)["stock"]
    return {row["owner"]: row["quantity"] for row in rows}


def pick_two_orders(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    for number in ("A", "B"):
        _order(invoke, number, "C1", "4")
        _ok(invoke, "pick", number)


def test_called_off_pick_and_manual_return(invoke: Invoke) -> None:
    pick_two_orders(invoke)
    cmd = ("order", "cancel", "A", "--put-back", "R1")
    assert "bay " + " ".join(cmd) in invoke(*cmd[:3]).stderr
    _ok(invoke, *cmd)
    # 10 - 8 + 4 = 6. The other 4 must still be in staging.
    assert stock_at(invoke, "R1") == {"C1": "6"}
    assert stock_at(invoke, "STAGE") == {"C1": "4"}
    _ok(invoke, "stock", "move", *BOLT, "--from", "STAGE", "--to", "R1", "--quantity", "4")
    assert "cancelled" in _ok(invoke, "order", "cancel", "B")
    assert stock_at(invoke, "R1") == {"C1": "10"}


def test_put_back_keeps_units_with_and_without_a_lot(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "3")
    label = result(invoke, "stock", "on-hand", "--location", "R1")["stock"][0]["lot_id"]
    assert label
    _ok(invoke, "receipt", "add", "--number", "D", "--supplier", "SUP", "--customer", "C1")
    _ok(invoke, "receipt", "add-line", "D", "--item", "BOLT", "--quantity", "2")
    _ok(invoke, "receipt", "post", "D")
    _ok(invoke, "putaway", "place", "--item", "BOLT", "--location", "R2", "--quantity", "2")
    _order(invoke, "A", "C1", "5")
    _ok(invoke, "pick", "A")
    _ok(invoke, "location", "max-lots", "R1", "--lots", "2")
    _ok(invoke, "order", "cancel", "A", "--put-back", "R1")
    # Three labelled and two unlabelled units return as distinct balances.
    stock = result(invoke, "stock", "on-hand", "--location", "R1")["stock"]
    assert {(r["owner"], r["lot_id"], r["quantity"]) for r in stock} == {
        ("C1", label, "3"),
        ("C1", None, "2"),
    }


def test_manual_return_protects_the_next_pick(invoke: Invoke) -> None:
    pick_two_orders(invoke)
    # Returning five of eight leaves only three for B's four. Replace the missing unit.
    _ok(invoke, "stock", "move", *BOLT, "--from", "STAGE", "--to", "R1", "--quantity", "5")
    assert "does not cover other picked orders" in invoke("order", "cancel", "A").stderr
    _ok(invoke, "stock", "move", *BOLT, "--from", "R1", "--to", "STAGE", "--quantity", "1")
    _ok(invoke, "order", "cancel", "A")
    assert stock_at(invoke, "STAGE") == {"C1": "4"}
    _ok(invoke, "pack", "B")
    _ok(invoke, "ship", "B")


def test_count_shared_lot(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "12")
    _receive(invoke, "C2", "8")
    _ok(invoke, "count", "open", "--number", "K", "--location", "R1")
    lines = result(invoke, "count", "show", "K")["lines"]
    assert {line["owner"] for line in lines} == {"C1", "C2"}
    cmd = ("count", "record", "K", *BOLT, "--counted")
    assert "--customer" in invoke(*cmd, "10").stderr
    for customer, qty in (("C1", "10"), ("C2", "9")):
        _ok(invoke, *cmd, qty, "--customer", customer)
    # 12 - 2 and 8 + 1, independently.
    _ok(invoke, "count", "post", "K")
    assert stock_at(invoke, "R1") == {"C1": "10", "C2": "9"}


def test_capacity_on_move_return_and_count(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "500")
    move = ("stock", "move", *BOLT, "--quantity", "500", "--from", "R1", "--to", "R2")
    _ok(invoke, *move)
    _receive(invoke, "C2", "2")
    # 500 + 1 exceeds R2 by one. 501 exceeds R1 by one.
    assert "cannot take" in invoke(*move[:7], "1", *move[8:]).stderr
    _order(invoke, "A", "C2", "1")
    _ok(invoke, "pick", "A")
    assert "cannot take" in invoke("order", "cancel", "A", "--put-back", "R2").stderr
    _ok(invoke, "order", "cancel", "A", "--put-back", "R1")
    _ok(invoke, "count", "open", "--number", "K", "--location", "R1")
    _ok(invoke, "count", "record", "K", *BOLT, "--counted", "501")
    assert "cannot take" in invoke("count", "post", "K").stderr
    assert stock_at(invoke, "R1") == {"C2": "2"}


def test_hold_outlives_limit_override(invoke: Invoke, desk_clock: FixedClock) -> None:
    price_month(invoke, desk_clock)
    # 31.00 open is 11.00 over the 20.00 limit. Releasing the hold leaves that limit intact.
    _ok(invoke, "partner", "credit-limit", "C1", "--amount", "20")
    _ok(invoke, "partner", "hold", "C1", "--reason", "review")
    cmd = ("order", "add", "--number", "A", "--customer", "C1", "--allow-over-limit")
    assert "partner release C1" in invoke(*cmd).stderr
    _ok(invoke, "partner", "release", "C1")
    assert "over their credit limit" in invoke(*cmd[:-1]).stderr
    _ok(invoke, *cmd)


def post_unassigned(invoke: Invoke, number: str, quantity: str) -> str:
    _ok(invoke, "receipt", "add", "--number", number, "--supplier", "SUP")
    _ok(invoke, "receipt", "add-line", number, *BOLT, "--quantity", quantity)
    return _ok(invoke, "receipt", "post", number)


def test_owner_after_a_move_and_a_loss(invoke: Invoke, desk_clock: FixedClock) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    posted = post_unassigned(invoke, "D", "10")
    assert "Nobody will be billed" in posted
    assert "receipt assign D" in posted
    _ok(invoke, "putaway", "place", *BOLT, "--location", "R1", "--quantity", "10")
    rate(invoke, "pick", "0.10")
    rate(invoke, "receipt", "0.25")
    day(desk_clock, 3, 11)
    _ok(invoke, "stock", "move", *BOLT, "--from", "R1", "--to", "R2", "--quantity", "4")
    _ok(
        invoke,
        "stock",
        "write-off",
        *BOLT,
        "--location",
        "R2",
        "--quantity",
        "1",
        "--reason",
        "loss",
    )
    day(desk_clock, 4, 1)
    # Ten units for ten days and nine for 21, plus ten received at 0.25.
    assert result(invoke, "billing", "run", *MARCH)["total"] == "28.90"
    assert result(invoke, "handling", "run", *MARCH)["total"] == "2.50"
    assert "receipt assign D --customer CODE" in _ok(invoke, "report", "unbilled")
    before = snapshot(invoke, "2027-04-01", issued=False)
    day(desk_clock, 4, 2)
    fixed = _ok(invoke, "receipt", "assign", "D", "--customer", "C1")
    assert "1 BOLT L1 left unassigned" in fixed
    assert stock_at(invoke, "R1") == {"C1": "6"}
    assert stock_at(invoke, "R2") == {"C1": "3"}
    assert bill(invoke, "I")["total"] == "31.40"
    assert snapshot(invoke, "2027-04-01", issued=False) == before
    _order(invoke, "A", "C1", "9")
    _ship(invoke, "A")


def test_shared_unassigned_stock_keeps_the_other_receipt(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    for number in ("A", "B"):
        post_unassigned(invoke, number, "6")
    _ok(invoke, "putaway", "place", *BOLT, "--location", "R1", "--quantity", "10")
    rate(invoke, "pick", "0.10")
    day(desk_clock, 4, 1)
    result(invoke, "billing", "run", *MARCH)
    _ok(invoke, "receipt", "assign", "B", "--customer", "C2")
    # FIFO puts all six A and only four B on the shelf. Two B remain at the dock.
    assert stock_at(invoke, "R1") == {"C2": "4", "unassigned": "6"}
    assert bill(invoke, "B1", customer="C2")["total"] == "12.40"
    _ok(invoke, "receipt", "assign", "A", "--customer", "C1")
    assert bill(invoke, "A1")["total"] == "18.60"


def test_assigned_stock_can_supplement_a_billed_shelf(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    post_unassigned(invoke, "D", "5")
    _ok(invoke, "putaway", "place", *BOLT, "--location", "R1", "--quantity", "5")
    rate(invoke, "pick", "0.10")
    day(desk_clock, 4, 1)
    result(invoke, "billing", "run", *MARCH)
    # The first ten cost 31.00 and the five newly attributed units cost 15.50.
    first = bill(invoke, "I")
    assert first["total"] == "31.00"
    _ok(invoke, "receipt", "assign", "D", "--customer", "C1")
    assert stock_at(invoke, "R1") == {"C1": "15"}
    second = bill(invoke, "S", "--supplement")
    assert second["total"] == "15.50"
    assert result(invoke, "report", "unbilled")["total"] == "0.00"
    # Correct the first ten only, leaving nine at 3.10 each.
    correction = ("billing", "correct", first["lines"][0]["source_id"])
    assert result(invoke, *correction, "--by", "-1", "--reason", "recount")["after"] == "27.90"
    assert result(invoke, "invoice", "show", "S")["outstanding"] == "15.50"


def price_month(invoke: Invoke, clock: FixedClock) -> None:
    day(clock, 2, 28)
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    _receive(invoke, "C2", "5")
    rate(invoke, "pick", "0.10")
    day(clock, 4, 1)
    result(invoke, "billing", "run", *MARCH)
    bill(invoke, "I")
    bill(invoke, "II", customer="C2")
    _ok(invoke, "invoice", "pay", "II", "--amount", "15.50")


def test_held_is_not_debt(invoke: Invoke, desk_clock: FixedClock) -> None:
    price_month(invoke, desk_clock)
    before = snapshot(invoke, "2027-04-01")
    day(desk_clock, 4, 2)
    _ok(invoke, "invoice", "credit", "II", "--amount", "5.01", "--reason", "return")
    # C1 owes 10 * 31 * 0.10 = 31.00. C2 has 5.01 held on its paid 15.50.
    for name in ("aging", "ar", "balances", "revenue"):
        report = result(invoke, "report", name)
        assert report["open_money" if name == "ar" else "open"] == "31.00"
        assert report["held_money"] == "5.01"
    for name in ("aging", "ar"):
        report = result(invoke, "report", name, "--by-customer")
        assert [row["customer"] for row in report["customers"]] == ["C1"]
        assert report["held_only"] == {"C2": "5.01"}
    held = result(invoke, "invoice", "list", "--customer", "C2")["invoices"][0]
    assert (held["open"], held["held_money"]) == ("0.00", "5.01")
    assert result(invoke, "invoice", "list", "--open")["count"] == 1
    bands = result(invoke, "report", "aging", "--compare-days", "1")["bands"]
    assert [(b["held_then"], b["held_now"]) for b in bands if b["held_now"] != "0.00"] == [
        ("0.00", "5.01")
    ]
    assert result(invoke, "report", "open-bills")["count"] == 1
    assert snapshot(invoke, "2027-04-01") == before


def test_retry_missing_rate_and_supplement(invoke: Invoke, desk_clock: FixedClock) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    rate(invoke, "pick", "0.20", "2027-03-11")
    day(desk_clock, 4, 1)
    # 21 days priced at 0.20, then the first 10 at 0.10. Handling is 10 * 0.25.
    priced = result(invoke, "billing", "run", *MARCH)
    assert priced["total"] == "42.00"
    assert priced["missing_rates"][0]["quantity"] == "100"
    first = bill(invoke, "I")
    assert "handling was not run" in first["warnings"][0]
    assert "no handling rate for receipt, C1: 10 units" in _ok(invoke, "handling", "run", *MARCH)
    waiting = _ok(invoke, "report", "unbilled")
    assert "100 unit-days" in waiting
    assert "10 units" in waiting
    before = snapshot(invoke, "2027-04-01")
    day(desk_clock, 4, 2)
    rate(invoke, "pick", "0.10")
    rate(invoke, "receipt", "0.25")
    for command, total in (("billing", "10.00"), ("handling", "2.50")):
        assert result(invoke, command, "run", *MARCH)["total"] == total
    cmd = ("invoice", "issue", "--number", "S", "--customer", "C1", *MARCH)
    assert "bay " + " ".join((*cmd, "--supplement")) in invoke(*cmd).stderr
    extra = result(invoke, *cmd, "--supplement")
    assert extra["total"] == "12.50"
    assert "no customer has been billed twice" in _ok(invoke, "report", "double-billed")
    storage = next(
        row for row in result(invoke, "invoice", "show", "S")["lines"] if row["source"] == "storage"
    )
    assert (
        storage["item"],
        storage["place"],
        storage["days"],
        storage["quantity_days"],
        storage["rate"],
    ) == ("BOLT", "R1", "10", "100", "0.10")
    assert {r["source_id"] for r in extra["lines"]}.isdisjoint(
        r["source_id"] for r in first["lines"]
    )
    assert (
        "nothing to invoice"
        in invoke(
            "invoice", "issue", "--number", "T", "--customer", "C1", *MARCH, "--supplement"
        ).stderr
    )
    assert result(invoke, "report", "unbilled")["missing_rates"] == []
    assert result(invoke, "invoice", "show", "I")["total"] == "42.00"
    # One unit less reduces I by 21 * 0.20 and S by 10 * 0.10.
    _ok(invoke, "billing", "correct", storage["source_id"], "--by", "-1", "--reason", "recount")
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "37.80"
    assert result(invoke, "invoice", "show", "S")["outstanding"] == "11.50"
    assert snapshot(invoke, "2027-04-01") == before
    # 42.00 + 12.50 over the 31 days of March. The supplement adds no days.
    march = result(invoke, "report", "bill-days-month")["months"][0]
    assert (march["bills"], march["days"], march["average_days"]) == (2, 31, 31)
    assert march["per_day"] == "1.76"
    day(desk_clock, 5, 1)
    april = ("--from", "2027-04-01", "--to", "2027-05-01")
    _ok(invoke, "billing", "run", *april)
    _ok(invoke, "invoice", "issue", "--number", "A", "--customer", "C1", *april)
    assert "no customer has been billed twice" in _ok(invoke, "report", "double-billed")


def test_duplicate_credit_and_cancelled_refund(invoke: Invoke, desk_clock: FixedClock) -> None:
    price_month(invoke, desk_clock)
    for kind in ("credit", "refund"):
        cmd = ("invoice", kind, "II", "--amount", "2", "--reason", "return")
        first = result(invoke, *cmd)
        if kind == "refund":
            _ok(invoke, "invoice", "cancel", first["id"], "--reason", "mistake")
            result(invoke, *cmd)
        assert "--separate" in invoke(*cmd).stderr
        result(invoke, *cmd, "--separate")
    # Two credits of 2.00 less two active refunds of 2.00.
    assert result(invoke, "invoice", "show", "II")["held_money"] == "0.00"


def test_future_bank_line_and_void_balance(
    invoke: Invoke, desk_clock: FixedClock, tmp_path: Path
) -> None:
    price_month(invoke, desk_clock)
    file = tmp_path / "cash.csv"
    file.write_text("paid_on,amount,invoice,reference\n2027-04-02,1,I,T\n", encoding="utf-8")
    for flags in [(), ("--record",)]:
        preview = invoke("invoice", "import", "--file", str(file), *flags)
        assert "line 2: 2027-04-02 is in the future" in preview.stdout
    _ok(invoke, "invoice", "fee", "I", "--amount", "20", "--reason", "wrap")
    assert "took 20.00 USD back off" in _ok(
        invoke, "invoice", "uncharge", "I", "--amount", "20", "--reason", "error"
    )
    # 31.00 - 6.00 = 25.00 still open when voided.
    _ok(invoke, "invoice", "credit", "I", "--amount", "6", "--reason", "return")
    assert "25.00 USD no longer owed" in _ok(
        invoke, "invoice", "void", "I", "--replace", "--reason", "error"
    )


def test_real_schema_31_balances_survive_migrate(
    invoke: Invoke, config: Config, desk_clock: FixedClock
) -> None:
    stamp = "2026-12-01T09:00:00.000000+00:00"
    config.ensure_directories()
    with Database.open(config.database_path, create=True) as db:
        apply_migrations(db, clock=desk_clock, migrations=MIGRATIONS[:31])
        with db.transaction() as tx:
            tx.execute(
                """INSERT INTO item
                   (id,sku,name,uom,handling_class,storage_requirement,status,created_at,updated_at)
                   VALUES ('i','BOLT','Bolt','each','standard','ambient','active',?,?)""",
                (stamp, stamp),
            )
            tx.execute(
                """INSERT INTO location
                   (id,code,kind,aisle,bay,level,capacity_milli,status,created_at,updated_at)
                   VALUES ('r','R1','pick',1,1,1,100000,'active',?,?)""",
                (stamp, stamp),
            )
            for number, paid in (("I", 300), ("II", 1100)):
                # Each charge in schema 31 prices 110 unit-days at 0.10 USD.
                tx.execute(
                    """INSERT INTO storage_charge VALUES
                       (?,'2026-11-01','2026-12-01',30,'r','i',NULL,110000,10,'USD',1100,?,?,NULL,
                        '2026-11-01','2026-12-01',NULL)""",
                    (number, stamp, stamp),
                )
                tx.execute("INSERT INTO storage_terms VALUES (?,NULL,NULL,0,0,0)", (number,))
                tx.execute(
                    """INSERT INTO invoice
                    (id,number,period_start,period_end,currency,total_cents,
                     issued_at,created_at,updated_at)
                    VALUES (?,?,'2026-11-01','2026-12-01','USD',1100,?,?,?)""",
                    (number, number, stamp, stamp, stamp),
                )
                tx.execute(
                    """INSERT INTO invoice_line VALUES (?,?,'storage',?,1100,?,?)""",
                    (number, number, number, stamp, stamp),
                )
                tx.execute(
                    """INSERT INTO invoice_payment
                    (id,invoice_id,amount_cents,currency,paid_at,created_at,updated_at)
                    VALUES (?,?,?,'USD',?,?,?)""",
                    (number, number, paid, stamp, stamp, stamp),
                )
            tx.execute(
                """INSERT INTO invoice_credit
                (id,invoice_id,amount_cents,currency,reason,credited_at,created_at,updated_at)
                VALUES ('c','II',123,'USD','return',?,?,?)""",
                (stamp, stamp, stamp),
            )

        def figures() -> dict[str, balance.Totals]:
            tx = db.read()
            return {i.number: balance.amounts(tx, i) for i in invoicing.list_invoices(tx)}

        before = figures()
        assert result(invoke, "migrate")["applied"] == [32]
        assert db.read().query_all("PRAGMA foreign_key_check") == []
        assert before == figures()
        assert db.read().count("SELECT COUNT(*) FROM storage_terms WHERE by_milli IS NULL") == 2
        for number in before:
            shown = result(invoke, "invoice", "show", number)
            assert shown["lines"][0]["quantity_days"] == "110"
            assert shown["lines"][0]["current"] == "11.00"
    # I owes 11 - 3 = 8. II was paid 11 and credited 1.23.
    assert result(invoke, "invoice", "show", "I")["outstanding"] == "8.00"
    assert result(invoke, "invoice", "show", "II")["held_money"] == "1.23"


def test_moving_obeys_storage_and_mixing(invoke: Invoke) -> None:
    _warehouse(invoke)
    _receive(invoke, "C1", "10")
    _ok(
        invoke,
        "location",
        "add",
        "--code",
        "COLD",
        "--aisle",
        "2",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "30",
        "--storage",
        "chilled",
    )
    _ok(invoke, "item", "add", "--sku", "NUT", "--name", "Nut")
    _ok(invoke, "receipt", "add", "--number", "N", "--supplier", "SUP", "--customer", "C1")
    _ok(invoke, "receipt", "add-line", "N", "--item", "NUT", "--quantity", "1")
    _ok(invoke, "receipt", "post", "N")
    _ok(invoke, "putaway", "place", "--item", "NUT", "--quantity", "1", "--location", "R2")
    # Both have room for one unit, neither can take this item.
    for target in ("COLD", "R2"):
        refused = invoke("stock", "move", *BOLT, "--quantity", "1", "--from", "R1", "--to", target)
        assert "cannot take" in refused.stderr
    assert stock_at(invoke, "R1") == {"C1": "10"}


def test_short_shipment_stays_on_order_and_bill(invoke: Invoke, desk_clock: FixedClock) -> None:
    day(desk_clock, 3, 1)
    _warehouse(invoke)
    _receive(invoke, "C1", "4")
    _order(invoke, "A", "C1", "6")
    _ok(invoke, "pick", "A", "--short")
    _ok(invoke, "pack", "A")
    _ok(invoke, "ship", "A", "--short")
    assert result(invoke, "order", "show", "A")["order"]["shipped"] == "4"
    rate(invoke, "shipment", "0.25")
    day(desk_clock, 4, 1)
    # Only four left the building at 0.25 each.
    result(invoke, "handling", "run", *MARCH)
    assert bill(invoke, "I")["total"] == "1.00"


def test_one_expiry_day_even_east_of_utc(invoke: Invoke, desk_clock: FixedClock) -> None:
    day(desk_clock, 1, 10)
    _ok(invoke, "init", "--timezone-offset-hours", "3")
    seed_open_order(invoke)
    # Four pages give the same last usable day even at a positive local offset.
    for args in (
        ("lot", "list"),
        ("lot", "show", "L-1"),
        ("expiry", "report"),
        ("stock", "expiry", "MILK-1"),
    ):
        assert "2027-01-15" in _ok(invoke, *args)
    _ok(invoke, "pick", "SO-1")
    _ok(invoke, "pack", "SO-1")
    day(desk_clock, 1, 16)
    assert "expired on 2027-01-15" in invoke("ship", "SO-1").stderr
