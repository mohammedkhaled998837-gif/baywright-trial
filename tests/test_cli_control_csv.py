"""The CSV exports on the receipt and audit control pages."""

from __future__ import annotations

from pathlib import Path

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_receipt_trace_writes_its_moves(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("receipt", "trace", "DN-1", "--csv", "-")
    header = written.stdout.splitlines()[0]
    assert header.startswith("AT,KIND,SKU,PLACE,MOVED")
    assert "MILK-1" in written.stdout


def test_receipt_gaps_write_their_rows(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    written = invoke("report", "receipt-gaps", "--csv", "-")
    assert written.stdout.splitlines()[0] == "NUMBER,SKU,CLAIMED,MOVED,GAP"
    assert "DN-1,MILK-1,10,0,-10" in written.stdout


def test_putaway_lag_writes_its_waits(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "putaway-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "NUMBER,POSTED,PLACED,WAIT"
    assert "DN-1" in written.stdout


def test_change_volume_writes_its_rows(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "change-volume", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ENTITY,CHANGES,RECORDS,ACTORS,PER RECORD,LAST"
    assert "item" in written.stdout


def test_a_csv_target_file_is_written(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "gaps.csv"
    written = invoke("report", "receipt-gaps", "--csv", str(target))
    assert written.exit_code == 0
    assert target.exists()


def test_receipt_gaps_can_be_narrowed_to_one_supplier(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-2")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "5",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    mine = invoke("report", "receipt-gaps", "--supplier", "SUP-2")
    assert "DN-2" in mine.stdout
    assert "DN-1" not in mine.stdout
    other = invoke("report", "receipt-gaps", "--supplier", "SUP-1")
    assert "DN-1" in other.stdout
    assert "DN-2" not in other.stdout


def test_the_putaway_page_can_show_only_the_unplaced(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET occurred_at = '2027-01-01T00:00:00+00:00'"
            " WHERE reference_type = 'putaway'"
        )
        tx.execute(
            "UPDATE receipt SET posted_at = '2026-12-30T00:00:00+00:00' WHERE number = 'DN-1'"
        )
        tx.execute(
            "UPDATE receipt SET posted_at = '2026-12-31T00:00:00+00:00' WHERE number = 'DN-2'"
        )
    printed = invoke("report", "putaway-lag", "--unplaced-only")
    assert "DN-2" in printed.stdout
    assert "DN-1" not in printed.stdout
