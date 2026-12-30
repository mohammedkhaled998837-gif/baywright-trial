"""The one-line-bills report: bills that carry a single line."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import bills_one_line, invoicing
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def _issued(invoke: Invoke) -> str:
    """A priced period issued as one bill, and its number."""
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    return "INV-1"


def test_a_bill_with_many_lines_is_not_listed(invoke: Invoke) -> None:
    _issued(invoke)
    result = invoke("report", "bills-one-line")
    assert result.exit_code == 0
    assert "INV-1" not in result.stdout
    assert "no live bill carries a single line" in result.stdout


def test_a_bill_with_one_line_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    invoice = SimpleNamespace(
        id="inv-9",
        number="INV-9",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 7),
        voided_at=None,
        total=Money(1200),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])

    class FakeTx:
        def query_all(self, sql: str, parameters: object = None) -> list[dict[str, object]]:
            return [{"invoice_id": "inv-9", "lines": 1}]

    rows = bills_one_line.bills_with_one_line(FakeTx())  # type: ignore[arg-type]
    assert [(row.number, row.total.cents) for row in rows] == [("INV-9", 1200)]


def test_the_page_lists_a_one_line_bill(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    row = bills_one_line.SingleLineBill(
        number="INV-9", period="2026-03-01..2026-03-07", total=Money(1200)
    )
    monkeypatch.setattr(bills_one_line, "bills_with_one_line", lambda _tx: [row])
    invoke("init")
    report = json.loads(invoke("--json", "report", "bills-one-line").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["number"] == "INV-9"
    result = invoke("report", "bills-one-line")
    assert "1 live bills carry a single line" in result.stdout


def test_a_book_with_no_bill_says_none_carries_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bills-one-line")
    assert result.exit_code == 0
    assert "INV-1" not in result.stdout
    assert "no live bill carries a single line" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    _issued(invoke)
    target = tmp_path / "bills.csv"
    result = invoke("report", "bills-one-line", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,PERIOD,TOTAL"
