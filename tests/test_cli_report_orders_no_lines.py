"""The empty-orders report: orders opened with nothing on them."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from baywright.store import orders, orders_no_lines
from tests.conftest import Invoke


class FakeTx:
    """A transaction that answers the empty-order lookup with two ids."""

    def query_all(self, sql: str, parameters: Any = None) -> list[dict[str, Any]]:
        assert "order_line" in sql
        return [{"order_id": "o-1"}, {"order_id": "o-2"}]


def test_the_store_lists_only_orders_with_no_lines(monkeypatch: pytest.MonkeyPatch) -> None:

    made = datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc)
    rows = [
        SimpleNamespace(
            id="o-1", number="SO-2", status=SimpleNamespace(value="open"), created_at=made
        ),
        SimpleNamespace(
            id="o-3", number="SO-1", status=SimpleNamespace(value="open"), created_at=made
        ),
    ]
    monkeypatch.setattr(orders, "list_orders", lambda *_a, **_k: rows)
    found = orders_no_lines.orders_without_lines(FakeTx())  # type: ignore[arg-type]
    assert [row.number for row in found] == ["SO-2"]


def test_a_book_with_no_order_says_every_one_carries_something(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "orders-no-lines")
    assert result.exit_code == 0
    assert "every order carries something" in result.stdout


def test_an_empty_order_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:

    row = orders_no_lines.EmptyOrder(
        number="SO-9", status="open", created_at="2026-03-02T08:00:00+00:00"
    )
    monkeypatch.setattr(orders_no_lines, "orders_without_lines", lambda _tx: [row])
    invoke("init")
    report = json.loads(invoke("--json", "report", "orders-no-lines").stdout)
    assert report["count"] == 1
    assert report["orders"][0]["status"] == "open"
    result = invoke("report", "orders-no-lines")
    assert "SO-9" in result.stdout
    assert "1 orders carry nothing" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    row = orders_no_lines.EmptyOrder(
        number="SO-9", status="open", created_at="2026-03-02T08:00:00+00:00"
    )
    monkeypatch.setattr(orders_no_lines, "orders_without_lines", lambda _tx: [row])
    invoke("init")
    target = tmp_path / "empty.csv"
    result = invoke("report", "orders-no-lines", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ORDER,STATUS,CREATED AT"
