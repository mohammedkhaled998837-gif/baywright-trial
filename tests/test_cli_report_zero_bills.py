"""The zero-bills report: live bills that came to nothing."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import invoicing
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "zero-bills")
    assert result.exit_code == 0
    assert "no live bill came to nothing" in result.stdout


def test_a_priced_bill_is_not_zero(invoke: Invoke) -> None:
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
    result = invoke("report", "zero-bills")
    assert result.exit_code == 0
    assert "no live bill came to nothing" in result.stdout


def test_a_zero_bill_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    invoice = SimpleNamespace(
        customer_code="CUS-1",
        customer_id="CUS-1",
        number="INV-9",
        period_start=TODAY,
        period_end=TODAY,
        line_count=0,
        voided_at=None,
        total=Money(0),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    invoke("init")
    report = json.loads(invoke("--json", "report", "zero-bills").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["number"] == "INV-9"
    result = invoke("report", "zero-bills")
    assert "came to nothing" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "zero.csv"
    result = invoke("report", "zero-bills", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,PERIOD,LINES"
