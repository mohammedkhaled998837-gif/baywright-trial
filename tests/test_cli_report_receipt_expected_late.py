"""The late-arrivals report: receipts posted after the day they were expected."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.db.connection import Transaction
from baywright.store import receipt_expected_late, receiving
from tests.conftest import Invoke, seed_open_order


def test_a_book_with_no_promised_receipt_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipt-late")
    assert result.exit_code == 0
    assert "no receipt has been promised a day and posted" in result.stdout


def test_a_receipt_with_no_promise_is_not_late(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-late").stdout)
    assert report["count"] == 0


def test_a_late_receipt_is_counted_with_its_days(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    promised = SimpleNamespace(
        expected_at=datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc),
        posted_at=datetime(2026, 3, 4, 9, 0, tzinfo=timezone.utc),
    )
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: [promised])
    months = receipt_expected_late.by_month(transaction)
    assert len(months) == 1
    assert months[0].month == "2026-03"
    assert months[0].promised == 1
    assert months[0].late == 1
    assert months[0].worst_days == 3
    assert months[0].share_basis_points == 10_000


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "late.csv"
    result = invoke("report", "receipt-late", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,PROMISED,LATE,WORST DAYS,LATE %"
