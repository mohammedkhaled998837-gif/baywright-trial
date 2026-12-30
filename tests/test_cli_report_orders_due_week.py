"""The due-this-week report: open orders the week can still fix."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import orders, orders_due_week, partners
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_THREE_DAYS = (TODAY + timedelta(days=3)).isoformat()
IN_THIRTY_DAYS = (TODAY + timedelta(days=30)).isoformat()


def _order_due(invoke: Invoke, requested: str) -> None:
    """An open order with one line, due on the given day."""
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1", "--requested", requested)
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "2")
    invoke("order", "open", "SO-2")


def test_an_order_due_in_three_days_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _order_due(invoke, IN_THREE_DAYS)
    report = json.loads(invoke("--json", "report", "orders-due-week").stdout)
    assert report["count"] == 1
    assert report["orders"][0]["number"] == "SO-2"
    assert report["orders"][0]["days_left"] == 3
    result = invoke("report", "orders-due-week")
    assert "1 open orders are due this week" in result.stdout


def test_an_order_due_next_month_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _order_due(invoke, IN_THIRTY_DAYS)
    result = invoke("report", "orders-due-week")
    assert result.exit_code == 0
    assert "no open order is due this week" in result.stdout


def test_an_order_with_no_date_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "orders-due-week")
    assert "SO-1" not in result.stdout
    assert "no open order is due this week" in result.stdout


class FakeTx:
    """A transaction the report never queries directly."""


def test_the_horizon_is_counted_from_the_day_given(monkeypatch: pytest.MonkeyPatch) -> None:
    due = datetime(2026, 3, 4, 9, 0, tzinfo=timezone.utc)
    order = SimpleNamespace(number="SO-2", customer_id="CUS-1", requested_at=due, created_at=due)
    monkeypatch.setattr(orders, "list_orders", lambda *_a, **_k: [order])
    monkeypatch.setattr(partners, "codes_by_id", lambda *_a, **_k: {"CUS-1": "CUS-1"})
    now = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)
    rows = orders_due_week.orders_due(FakeTx(), now=now)  # type: ignore[arg-type]
    assert [(row.days_left, row.due_on) for row in rows] == [(3, "2026-03-04")]


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _order_due(invoke, IN_THREE_DAYS)
    target = tmp_path / "due.csv"
    result = invoke("report", "orders-due-week", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ORDER,CUSTOMER,DUE ON,DAYS LEFT"
