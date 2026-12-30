"""The bare-bills report: live bills that carry no lines."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import bills_no_lines, invoicing
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def _fake_invoice() -> SimpleNamespace:
    return SimpleNamespace(
        id="inv-9",
        number="INV-9",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 7),
        voided_at=None,
        total=Money(1200),
    )


def test_a_bill_with_lines_is_not_listed(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-07",
    )
    result = invoke("report", "bills-no-lines")
    assert result.exit_code == 0
    assert "every live bill carries lines" in result.stdout


def test_a_book_with_no_bill_says_every_bill_carries_lines(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bills-no-lines")
    assert result.exit_code == 0
    assert "every live bill carries lines" in result.stdout


def test_a_bare_bill_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [_fake_invoice()])
    invoke("init")
    report = json.loads(invoke("--json", "report", "bills-no-lines").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["number"] == "INV-9"
    result = invoke("report", "bills-no-lines")
    assert "1 live bills carry no lines" in result.stdout


class FakeTx:
    """A transaction with no bill lines at all."""

    def query_all(self, sql: str, parameters: object = None) -> list[dict[str, object]]:
        assert "invoice_line" in sql
        return []


def test_the_money_on_bare_bills_totals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [_fake_invoice()])
    assert bills_no_lines.money(FakeTx()).cents == 1200  # type: ignore[arg-type]


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [_fake_invoice()])
    invoke("init")
    target = tmp_path / "bare.csv"
    result = invoke("report", "bills-no-lines", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,PERIOD,TOTAL"
