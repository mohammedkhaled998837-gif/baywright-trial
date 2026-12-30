"""The missing-deliveries report: receipts that were due and never arrived."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import partners, receipts_expected_past, receiving
from tests.conftest import Invoke, seed_open_order


def test_a_receipt_due_last_month_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", "2026-03-05")
    report = json.loads(invoke("--json", "report", "receipts-expected-past").stdout)
    assert report["count"] == 1
    assert report["receipts"][0]["number"] == "DN-2"
    assert report["receipts"][0]["expected_on"] == "2026-03-05"
    assert report["receipts"][0]["days_late"] > 0
    result = invoke("report", "receipts-expected-past")
    assert "1 receipts are past their expected date" in result.stdout


def test_a_receipt_due_tomorrow_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", "2099-01-01")
    result = invoke("report", "receipts-expected-past")
    assert result.exit_code == 0
    assert "no receipt is past its expected date" in result.stdout


class FakeTx:
    """A transaction the report never queries directly."""


def test_the_lateness_is_counted_from_the_day_it_was_due(monkeypatch: pytest.MonkeyPatch) -> None:
    expected = datetime(2026, 3, 5, 8, 0, tzinfo=timezone.utc)
    receipt = SimpleNamespace(number="DN-2", supplier_id="SUP-1", expected_at=expected)
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: [receipt])
    monkeypatch.setattr(partners, "codes_by_id", lambda *_a, **_k: {"SUP-1": "SUP-1"})
    now = datetime(2026, 3, 12, 9, 0, tzinfo=timezone.utc)
    rows = receipts_expected_past.overdue_receipts(FakeTx(), now=now)  # type: ignore[arg-type]
    assert [(row.days_late, row.expected_on) for row in rows] == [(7, "2026-03-05")]


def test_a_book_with_no_receipt_says_nothing_is_late(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipts-expected-past")
    assert result.exit_code == 0
    assert "no receipt is past its expected date" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", "2026-03-05")
    target = tmp_path / "late.csv"
    result = invoke("report", "receipts-expected-past", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "RECEIPT,SUPPLIER,EXPECTED ON,DAYS LATE"
