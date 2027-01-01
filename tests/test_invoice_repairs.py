"""Correcting allocations, tax on extras and amounts given up."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.money import Money
from baywright.store import balance, invoicing
from tests.conftest import Invoke, seed_open_order
from tests.test_billing_repairs import result
from tests.test_every_command_smoke import leaf_commands

OCT = ("--from", "2026-10-01", "--to", "2026-11-01")
NOV = ("--from", "2026-11-01", "--to", "2026-12-01")
DEC = ("--from", "2026-12-01", "--to", "2027-01-01")


def reports(invoke: Invoke, day: str) -> dict[str, tuple[int, str, str]]:
    """Compare even the refusal to draft a letter on a closed bill."""
    extra = {
        "partner credit-file": ["CUS-1"],
        "lot show": ["L-1"],
        "stock expiry": ["MILK-1", "--days", "120"],
        "invoice letter": ["I"],
        "invoice late-fees": ["--rate", "1"],
        "invoice write-off-candidates": ["--older-than", "5", "--reason", "old"],
    }
    pages = {}
    for name, command in leaf_commands():
        if any(param.name == "as_of" for param in command.params):
            page = invoke("--json", *name.split(), *extra.get(name, []), "--as-of", day)
            if page.exit_code:
                assert name == "invoice letter", (name, page)
                assert "owes nothing" in page.stderr, page
            pages[name] = (page.exit_code, page.stdout, page.stderr)
    assert len(pages) >= 55
    return pages


def start(invoke: Invoke, clock: FixedClock, price: str) -> str:
    clock.set(datetime(2026, 9, 30, 12, tzinfo=timezone.utc))
    seed_open_order(invoke)
    result(
        invoke, "billing", "rate", "set", "--kind", "pick", "--rate", price, "--from", "2026-10-01"
    )
    clock.advance(days=32)
    return str(result(invoke, "billing", "run", *OCT)["charges"][0]["id"])


def bill(invoke: Invoke, name: str, period: tuple[str, ...], tax: str = "0") -> dict[str, Any]:
    return result(
        invoke,
        "invoice",
        "issue",
        "--number",
        name,
        "--customer",
        "CUS-1",
        "--tax-percent",
        tax,
        *period,
    )


def show(invoke: Invoke, number: str = "I") -> dict[str, Any]:
    return result(invoke, "invoice", "show", number)


def transfer(invoke: Invoke, clock: FixedClock) -> str:
    start(invoke, clock, "0.30")
    bill(invoke, "I", OCT)
    result(invoke, "invoice", "pay", "I", "--amount", "93")
    result(invoke, "invoice", "credit", "I", "--amount", "69.56", "--reason", "short")
    clock.advance(days=30)
    result(invoke, "billing", "run", *NOV)
    assert bill(invoke, "II", NOV, "10")["total"] == "99.00"
    move = result(invoke, "invoice", "apply", "I", "--to", "II", "--amount", "69.56")
    assert show(invoke, "II")["outstanding"] == "29.44"
    return str(move["id"])


def loss(invoke: Invoke, clock: FixedClock) -> str:
    charge = start(invoke, clock, "0.07")
    assert bill(invoke, "I", OCT)["total"] == "21.70"
    result(invoke, "invoice", "pay", "I", "--amount", "10")
    clock.advance(days=1)
    result(invoke, "invoice", "write-off", "I", "--reason", "closed")
    assert show(invoke)["written_off"] == "11.70"
    return charge


def test_cancel_both_legs_at_the_selected_close(invoke: Invoke, desk_clock: FixedClock) -> None:
    move = transfer(invoke, desk_clock)
    cmd = ("invoice", "cancel", move, "--reason", "wrong bill")
    assert "before the entry" in invoke(*cmd, "--on", "2026-11-30").stderr
    before = reports(invoke, "2026-12-01")
    desk_clock.advance(days=2)
    assert "cannot be in the future" in invoke(*cmd, "--on", "2026-12-04").stderr
    result(invoke, *cmd, "--on", "2026-12-02")
    assert show(invoke)["held_money"] == "69.56"
    assert show(invoke, "II")["outstanding"] == "99.00"
    assert result(invoke, "report", "ar", "--as-of", "2026-12-02")["held_money"] == "69.56"
    assert "already cancelled" in invoke(*cmd).stderr
    assert before == reports(invoke, "2026-12-01")
    for name in ("I", "II"):
        assert "wrong bill" in invoke("invoice", "statement", name).stdout


@pytest.mark.parametrize("refund", [False, True])
def test_spent_transfer_names_the_next_destination(
    invoke: Invoke, desk_clock: FixedClock, *, refund: bool
) -> None:
    move = transfer(invoke, desk_clock)
    desk_clock.advance(days=31)
    result(invoke, "billing", "run", *DEC)
    bill(invoke, "III", DEC)
    result(invoke, "invoice", "credit", "II", "--amount", "40", "--reason", "short")
    args = ("refund", "II") if refund else ("apply", "II", "--to", "III")
    used = result(invoke, "invoice", *args, "--amount", "10")
    cancel = ("invoice", "cancel", move, "--reason", "wrong")
    refusal = invoke(*cancel)
    assert refusal.exit_code == 1
    assert used["id"] in refusal.stderr
    assert ("refund" if refund else "III") in refusal.stderr
    assert show(invoke)["held_money"] == "0.00"
    desk_clock.advance(days=1)
    result(invoke, "invoice", "cancel", used["id"], "--reason", "retrace")
    assert "cancel on or after 2027-01-02" in invoke(*cancel, "--on", "2027-01-01").stderr
    result(invoke, *cancel)
    assert show(invoke)["held_money"] == "69.56"
    result(invoke, "invoice", "apply", "I", "--to", "III", "--amount", "69.56")
    assert show(invoke, "III")["outstanding"] == "23.44"


def test_void_lists_every_command_then_releases_the_service(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    move = transfer(invoke, desk_clock)
    paid = result(invoke, "invoice", "pay", "II", "--amount", "2")
    result(invoke, "invoice", "fee", "II", "--amount", "20", "--reason", "wrap")
    cmd = ("invoice", "void", "II", "--reason", "wrong tax")
    refused = invoke(*cmd)
    assert refused.exit_code == 1
    for blocker in (
        "invoice cancel " + paid["id"],
        "invoice cancel " + move,
        "invoice uncharge II --amount 20.00",
    ):
        assert blocker in refused.stderr
    for entry in (paid["id"], move):
        result(invoke, "invoice", "cancel", entry, "--reason", "wrong bill")
    assert "invoice uncharge II" in invoke(*cmd).stderr
    result(invoke, "invoice", "uncharge", "II", "--amount", "20", "--reason", "rebill")
    result(invoke, *cmd)
    assert bill(invoke, "IIB", NOV, "5")["total"] == "94.50"


def test_full_credit_can_be_explicitly_superseded(invoke: Invoke, desk_clock: FixedClock) -> None:
    start(invoke, desk_clock, "0.30")
    bill(invoke, "I", OCT, "10")
    result(invoke, "invoice", "credit", "I", "--amount", "102.30", "--reason", "replace")
    cmd = ("invoice", "void", "I", "--reason", "replace")
    assert "--replace" in invoke(*cmd).stderr
    result(invoke, *cmd, "--replace")
    assert bill(invoke, "IB", OCT, "5")["total"] == "97.65"


def test_manual_fee_declares_tax_and_takes_it_back(invoke: Invoke, desk_clock: FixedClock) -> None:
    start(invoke, desk_clock, "0.30")
    bill(invoke, "I", OCT, "10")
    cmd = ("invoice", "fee", "I", "--amount", "20", "--reason", "wrap")
    assert "untaxed" in invoke(*cmd).stdout
    added = result(invoke, *cmd, "--taxed")
    assert (added["amount"], added["tax"], added["net"]) == ("22.00", "2.00", "20.00")
    assert show(invoke)["outstanding"] == "144.30"
    assert result(invoke, "report", "tax-month")["months"][0]["tax"] == "11.30"
    before = reports(invoke, "2026-11-01")
    desk_clock.advance(days=1)
    undo = ("invoice", "uncharge", "I", "--reason", "returned", "--amount")
    assert "--taxed" in invoke(*undo, "20").stderr
    note = result(invoke, *undo, "5", "--taxed")
    assert note["tax"] == "-0.50"
    assert result(invoke, *undo, "15", "--taxed")["amount"] == "-16.50"
    assert result(invoke, "report", "tax-month")["months"][0]["tax"] == "9.30"
    assert show(invoke)["outstanding"] == "122.30"
    assert reports(invoke, "2026-11-01") == before


def test_recovery_is_dated_and_reversible(invoke: Invoke, desk_clock: FixedClock) -> None:
    loss(invoke, desk_clock)
    before = reports(invoke, "2026-11-02")
    desk_clock.advance(days=3)
    pay = ("invoice", "pay", "I", "--recover", "--reference", "T", "--amount", "11.70")
    payment = result(invoke, *pay, "--paid-on", "2026-11-04")
    assert show(invoke)["paid"] == "21.70"
    assert show(invoke)["written_off"] == show(invoke)["outstanding"] == "0.00"
    assert result(invoke, "report", "allowances")["total"] == "0.00"
    assert reports(invoke, "2026-11-02") == before
    earlier = reports(invoke, "2026-11-04")
    result(invoke, "invoice", "cancel", payment["id"], "--reason", "wrong")
    assert show(invoke)["written_off"] == "11.70"
    assert earlier == reports(invoke, "2026-11-04")
    result(invoke, *pay)
    assert result(invoke, "invoice", "statement", "I")["outstanding"] == "0.00"


def test_mistaken_loss_reopens_only_the_requested_amount(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    loss(invoke, desk_clock)
    desk_clock.advance(days=2)
    undo = ("invoice", "write-off", "I", "--reverse", "--reason", "mistake")
    assert "written off" in invoke(*undo, "--amount", "12").stderr
    assert "before" in invoke(*undo, "--on", "2026-11-01").stderr
    assert "future" in invoke(*undo, "--on", "2026-11-05").stderr
    result(invoke, *undo, "--amount", "4", "--on", "2026-11-03")
    assert show(invoke)["written_off"] == "7.70"
    assert result(invoke, "report", "ar", "--as-of", "2026-11-03")["open_money"] == "4.00"
    assert (
        "invoice write-off I --reverse"
        in invoke("invoice", "void", "I", "--reason", "wrong").stderr
    )
    result(invoke, *undo)
    assert show(invoke)["outstanding"] == "11.70"
    assert show(invoke)["paid"] == "10.00"
    assert "mistake" in invoke("invoice", "statement", "I").stdout


def test_quantity_reduces_the_loss_first(invoke: Invoke, desk_clock: FixedClock) -> None:
    charge = loss(invoke, desk_clock)
    before = reports(invoke, "2026-11-02")
    desk_clock.advance(days=1)
    cmd = ("billing", "correct", charge, "--reason", "short", "--quantity")
    result(invoke, *cmd, "5")
    assert show(invoke)["written_off"] == "0.85"
    assert show(invoke)["outstanding"] == "0.00"
    result(invoke, *cmd, "4")
    assert show(invoke)["written_off"] == "0.00"
    assert show(invoke)["held_money"] == "1.32"
    assert reports(invoke, "2026-11-02") == before


def test_recovery_rejects_impossible_amounts_without_booking_cash(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    loss(invoke, desk_clock)
    desk_clock.advance(days=31)
    pay = ("invoice", "pay", "I", "--recover", "--reference", "REC", "--amount")
    assert "only 11.70" in invoke(*pay, "12").stderr
    assert "before" in invoke(*pay, "1", "--paid-on", "2026-11-01").stderr
    assert "future" in invoke(*pay, "1", "--paid-on", "2026-12-04").stderr
    assert show(invoke)["paid"] == "10.00"
    assert result(invoke, *pay, "4")["recovered"] == "4.00"
    assert "already recorded" in invoke(*pay, "4").stderr
    assert show(invoke)["written_off"] == "7.70"
    assert result(invoke, "report", "allowances")["total"] == "7.70"
    cash = result(invoke, "report", "cash")["months"]
    assert [(v["month"], v["received"], v["written_off"]) for v in cash] == [
        ("2026-11", "10.00", "11.70"),
        ("2026-12", "4.00", "-4.00"),
    ]
    entries = result(invoke, "invoice", "write-offs", "I")["write_offs"]
    assert [entry["amount"] for entry in entries] == ["-4.00", "11.70"]
    assert result(invoke, "statement", "CUS-1")["outstanding"] == "0.00"


def test_replacing_does_not_bypass_cash_and_fee_blockers(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    move = transfer(invoke, desk_clock)
    result(invoke, "invoice", "fee", "II", "--amount", "20", "--taxed", "--reason", "wrap")
    result(invoke, "invoice", "credit", "II", "--amount", "29.44", "--reason", "replace")
    void = ("invoice", "void", "II", "--replace", "--reason", "wrong rate")
    rejected = invoke(*void)
    assert rejected.exit_code == 1
    assert move in rejected.stderr
    assert "uncharge II --amount 20.00 --taxed" in rejected.stderr
    before = reports(invoke, "2026-12-01")
    desk_clock.advance(days=1)
    result(invoke, "invoice", "cancel", move, "--reason", "replace")
    result(invoke, "invoice", "uncharge", "II", "--amount", "20", "--reason", "replace")
    result(invoke, *void)
    assert bill(invoke, "III", NOV, "5")["total"] == "94.50"
    assert reports(invoke, "2026-12-01") == before


def test_partial_fee_reversals_keep_the_last_cent_and_late_fees_are_untaxed(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    start(invoke, desk_clock, "0.30")
    result(invoke, "partner", "terms", "CUS-1", "--days", "2")
    bill(invoke, "I", OCT, "10")
    desk_clock.advance(days=1)
    fee = result(invoke, "invoice", "fee", "I", "--amount", "0.05", "--taxed", "--reason", "box")
    assert fee["tax"] == "0.01"
    undo = ("invoice", "uncharge", "I", "--reason", "duplicate", "--amount")
    assert "only 0.00" in invoke(*undo, "0.05", "--reversed-on", "2026-11-01").stderr
    assert result(invoke, *undo, "0.02")["amount"] == "-0.02"
    assert result(invoke, *undo, "0.03")["amount"] == "-0.04"
    desk_clock.advance(days=31)
    assert result(invoke, "invoice", "late-fees", "--rate", "1", "--record")["total"] == "1.02"
    assert result(invoke, "invoice", "fees", "I")["fees"][0]["taxed"] is False
    assert show(invoke)["net_tax"] == "9.30"
    assert show(invoke)["outstanding"] == "103.32"


def test_version_30_keeps_its_application_fee_and_write_off(
    tmp_path: Path, clock: FixedClock
) -> None:
    stamp = "2026-03-01T09:00:00.000000+00:00"
    with Database.open(tmp_path / "older.db", create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS[:30])
        with db.transaction() as tx:
            for key in ("A", "B"):
                tx.execute(
                    """INSERT INTO invoice
                    (id,number,period_start,period_end,currency,total_cents,
                    issued_at,created_at,updated_at,subtotal_cents,tax_basis_points,tax_cents)
                    VALUES (?,?,'2026-02-01','2026-03-01','USD',1100,?,?,?,1000,1000,100)""",
                    (key, key, stamp, stamp, stamp),
                )
            tx.execute(
                """INSERT INTO invoice_fee VALUES
                ('fee','B',200,'USD','wrap','2026-03-01',?,?)""",
                (stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_action
                (id,invoice_id,target_id,kind,amount_cents,reason,occurred_at,created_at,updated_at)
                VALUES ('move','A','B','apply',500,'towards B',?,?,?)""",
                (stamp, stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_payment
                (id,invoice_id,amount_cents,currency,paid_at,created_at,updated_at)
                VALUES ('pay','A',1100,'USD',?,?,?)""",
                (stamp, stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_credit
                (id,invoice_id,amount_cents,currency,reason,credited_at,created_at,updated_at,tax_cents)
                VALUES ('note','A',500,'USD','short',?,?,?,45)""",
                (stamp, stamp, stamp),
            )
            tx.execute(
                """INSERT INTO invoice_writeoff VALUES
                ('loss','B',800,'USD','closed',?,?,?)""",
                (stamp, stamp, stamp),
            )
        assert apply_migrations(db, clock=clock, migrations=MIGRATIONS) == [31, 32]
        tx = db.read()
        assert tx.query_all("PRAGMA foreign_key_check") == []
        assert balance.outstanding_of(tx, "A") == balance.outstanding_of(tx, "B") == Money(0)
        assert balance.taxable(tx, invoicing.require(tx, "B")).tax == Money(100)
        assert balance.written_off_of(tx, "B") == Money(800)


def test_goodwill_reduces_the_loss_before_it_becomes_customer_money(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    loss(invoke, desk_clock)
    before = show(invoke)
    desk_clock.advance(days=1)
    result(invoke, "invoice", "credit", "I", "--amount", "0.50", "--reason", "goodwill")
    after = show(invoke)
    assert Money.parse(after["written_off"]) == Money.parse(before["written_off"]) - Money(50)
    assert after["credited"] == "0.50"
    assert after["outstanding"] == "0.00"
    assert after.get("held_money", "0.00") == "0.00"


def test_an_older_book_names_the_upgrade_and_can_still_be_saved(
    invoke: Invoke, data_dir: Path, clock: FixedClock
) -> None:
    book = data_dir / "baywright.sqlite3"
    with Database.open(book, create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS[:30])
    for command in (("invoice", "list"), ("report", "cash"), ("item", "list")):
        refused = invoke(*command)
        assert refused.exit_code == 2
        assert "schema version 30" in refused.stderr
        assert "'bay backup'" in refused.stderr
        assert "'bay migrate'" in refused.stderr
    assert invoke("health").exit_code == 1
    assert invoke("backup").exit_code == 0
    assert invoke("migrate").exit_code == 0
    assert invoke("report", "cash").exit_code == 0


def test_a_book_from_a_newer_build_is_left_alone(
    invoke: Invoke, data_dir: Path, clock: FixedClock
) -> None:
    newer = MIGRATIONS[-1].version + 1
    with Database.open(data_dir / "baywright.sqlite3", create=True) as db:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS)
        with db.transaction() as tx:
            tx.execute("INSERT INTO schema_migrations VALUES (?, 'later', '2027-01-01')", (newer,))
    refused = invoke("report", "cash")
    assert refused.exit_code == 2
    assert "upgrade baywright" in refused.stderr
