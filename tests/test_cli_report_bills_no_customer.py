"""The orphan-bills report: live bills that belong to no customer."""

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


def test_a_bill_with_a_customer_is_not_an_orphan(invoke: Invoke) -> None:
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
    result = invoke("report", "bills-no-customer")
    assert result.exit_code == 0
    assert "every live bill belongs to a customer" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bills-no-customer")
    assert result.exit_code == 0
    assert "every live bill belongs to a customer" in result.stdout


def test_an_orphan_bill_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:

    invoice = SimpleNamespace(
        number="INV-9",
        period_start=TODAY,
        period_end=TODAY,
        customer_code=None,
        customer_id=None,
        voided_at=None,
        total=Money(1200),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    invoke("init")
    report = json.loads(invoke("--json", "report", "bills-no-customer").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["number"] == "INV-9"
    result = invoke("report", "bills-no-customer")
    assert "nobody can be asked for" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "orphans.csv"
    result = invoke("report", "bills-no-customer", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,PERIOD,TOTAL"
