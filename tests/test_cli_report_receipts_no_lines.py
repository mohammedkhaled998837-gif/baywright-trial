"""The empty-receipts report: posted receipts that carry nothing."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from baywright.store import partners, receipts_no_lines, receiving
from tests.conftest import Invoke


class FakeTx:
    """A transaction that answers the empty-receipt lookup with one id."""

    def query_all(self, sql: str, parameters: Any = None) -> list[dict[str, Any]]:
        assert "receipt_line" in sql
        return [{"receipt_id": "r-1"}, {"receipt_id": "r-2"}]


def test_the_store_keeps_only_posted_receipts_with_no_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    posted = datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc)
    rows = [
        SimpleNamespace(id="r-1", number="RCV-2", supplier_id="SUP-1", posted_at=posted),
        SimpleNamespace(id="r-2", number="RCV-1", supplier_id="SUP-1", posted_at=None),
        SimpleNamespace(id="r-3", number="RCV-3", supplier_id="SUP-1", posted_at=posted),
    ]
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: rows)
    monkeypatch.setattr(partners, "codes_by_id", lambda *_a, **_k: {"SUP-1": "SUP-1"})
    found = receipts_no_lines.receipts(FakeTx())  # type: ignore[arg-type]
    assert [row.number for row in found] == ["RCV-2"]


def test_a_book_with_no_receipt_says_every_one_carries_something(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipts-no-lines")
    assert result.exit_code == 0
    assert "every posted receipt carries something" in result.stdout


def test_an_empty_receipt_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:

    row = receipts_no_lines.EmptyReceipt(
        number="RCV-7", supplier="SUP-1", posted_at="2026-03-02T08:00:00+00:00"
    )
    monkeypatch.setattr(receipts_no_lines, "receipts", lambda _tx: [row])
    invoke("init")
    report = json.loads(invoke("--json", "report", "receipts-no-lines").stdout)
    assert report["count"] == 1
    assert report["receipts"][0]["number"] == "RCV-7"
    result = invoke("report", "receipts-no-lines")
    assert "RCV-7" in result.stdout
    assert "1 posted receipts carry nothing" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    row = receipts_no_lines.EmptyReceipt(
        number="RCV-7", supplier="SUP-1", posted_at="2026-03-02T08:00:00+00:00"
    )
    monkeypatch.setattr(receipts_no_lines, "receipts", lambda _tx: [row])
    invoke("init")
    target = tmp_path / "empty.csv"
    result = invoke("report", "receipts-no-lines", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "RECEIPT,SUPPLIER,POSTED AT"
