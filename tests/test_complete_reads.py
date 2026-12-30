"""A page of shelf rows is not an inventory or an invoice."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from baywright.clock import FixedClock, SystemClock
from baywright.db.connection import Database
from baywright.store.support import insert_record
from tests.conftest import Invoke, seed_open_order


def _more_shelves(database: Database, count: int) -> None:
    with database.transaction() as tx:
        tx.executemany(
            "INSERT INTO location (id,code,kind,aisle,bay,level,capacity_milli,status,"
            "created_at,updated_at) SELECT ?,?,kind,aisle,?,level,capacity_milli,status,"
            "created_at,updated_at FROM location WHERE code='A-01-01'",
            [(f"extra-{n}", f"P-{n}", n + 2) for n in range(count)],
        )
        # Copy the original movement, including ownership on databases with that column.
        row = tx.query_one("SELECT * FROM stock_move WHERE location_id IS NOT NULL LIMIT 1")
        assert row is not None
        for n in range(count):
            insert_record(
                tx,
                table="stock_move",
                values={**dict(row), "id": f"extra-{n}", "location_id": f"extra-{n}"},
            )


def test_all_shelves_feed_stock_figures_and_picks(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke, stocked="1", ordered="501")
    _more_shelves(database, 500)
    share = json.loads(invoke("--json", "report", "stock-share").stdout)
    assert share["items"][0]["units"] == 501
    assert invoke("allocate", "SO-1").exit_code == 0
    page = json.loads(invoke("--json", "stock", "on-hand", "--limit", "500").stdout)
    assert page["count"] == 500
    assert page["truncated"] is True
    assert "truncated" in invoke("stock", "on-hand", "--limit", "2").stdout.lower()


def test_a_page_that_fits_is_not_truncated(invoke: Invoke) -> None:
    seed_open_order(invoke)
    page = json.loads(invoke("--json", "stock", "on-hand", "--limit", "1").stdout)
    assert page["count"] == 1
    assert not page.get("truncated", False)


def test_invoice_collects_all_501_charges(
    invoke: Invoke, database: Database, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock.set(datetime(2026, 3, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(SystemClock, "now", lambda _self: clock.now())
    seed_open_order(invoke, stocked="1")
    _more_shelves(database, 500)
    period = ("--from", "2026-03-02", "--to", "2026-03-03")
    clock.set(datetime(2026, 3, 5, tzinfo=timezone.utc))
    assert (
        invoke(
            "billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", "2026-03-01"
        ).exit_code
        == 0
    )
    run = json.loads(invoke("--json", "billing", "run", *period).stdout)
    # 501 shelves x 1 unit x 1 day x 0.05 = 25.05. 500 would be 25.00.
    assert run["total"] == "25.05"
    issued = json.loads(
        invoke(
            "--json", "invoice", "issue", "--number", "I-1", "--customer", "CUS-1", *period
        ).stdout
    )
    assert issued["total"] == "25.05"
    assert len(issued["lines"]) == 501


def test_a_lot_page_includes_all_its_shelves(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke, stocked="1")
    _more_shelves(database, 2)
    assert invoke("lot", "hold", "L-1", "--reason", "inspection").exit_code == 0
    report = json.loads(invoke("--json", "report", "hold-by-item", "--limit", "1").stdout)
    assert report["lots"] == 1
    assert report["quantity"] == "3"
    assert not report.get("truncated", False)


def test_receivables_include_the_oldest_of_501_invoices(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        # 501 single-day bills at 0.05 each = 25.05. None has a payment.
        tx.executemany(
            "INSERT INTO invoice (id,number,period_start,period_end,currency,total_cents,"
            "subtotal_cents,customer_id,issued_at,created_at,updated_at) "
            "SELECT ?,?,date('2023-01-01',?),date('2023-01-01',?),'USD',5,5,id,"
            "'2025-01-01T00:00:00+00:00','now','now' FROM partner WHERE code='CUS-1'",
            [(f"i-{n}", f"INV-{n}", f"+{n} days", f"+{n + 1} days") for n in range(501)],
        )
    result = json.loads(invoke("--json", "report", "ar").stdout)
    assert result["open_invoices"] == 501
    assert result["open_money"] == "25.05"


def test_limited_report_warns_without_adding_a_csv_row(invoke: Invoke) -> None:
    seed_open_order(invoke)
    args = ("report", "change-volume", "--limit", "2")
    report = json.loads(invoke("--json", *args).stdout)
    assert report["rows"] == 2
    assert report["truncated"] is True
    csv = invoke(*args, "--csv", "-")
    assert csv.exit_code == 0
    assert "truncated" in csv.stderr.lower()
    assert "truncated" not in csv.stdout.lower()


def test_expiry_totals_cover_rows_outside_the_printed_page(
    invoke: Invoke, database: Database, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock.set(datetime(2026, 3, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(SystemClock, "now", lambda _self: clock.now())
    seed_open_order(invoke, stocked="1")
    _more_shelves(database, 500)
    # L-1 expires on 2027-01-15. All 501 one-unit balances have expired.
    clock.set(datetime(2027, 2, 1, tzinfo=timezone.utc))
    page = json.loads(invoke("--json", "expiry", "report", "--limit", "2").stdout)
    assert len(page["lots"]) == 2
    assert page["quantity"] == "501"
    assert page["expired"] == 501
    assert page["truncated"] is True
