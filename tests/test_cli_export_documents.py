"""`bay export` on the document kinds: receipts, orders, invoices and credits."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_receipts_export_their_number_supplier_and_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    document = invoke("export", "receipts").stdout
    assert document.splitlines()[0] == "number,supplier_code,status,expected_at,posted_at,lines"
    assert "DN-1,SUP-1,posted" in document


def test_orders_export_their_customer_and_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    document = invoke("export", "orders").stdout
    assert document.splitlines()[0] == "number,customer_code,status,requested_at,created_at,lines"
    assert "SO-1,CUS-1,open" in document


def test_invoices_export_their_period_and_total(invoke: Invoke) -> None:
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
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
        ).stdout
    )
    document = invoke("export", "invoices").stdout
    assert document.splitlines()[0] == (
        "number,customer_code,period_start,period_end,issued_at,total,currency"
    )
    assert f"INV-1,CUS-1,{YESTERDAY},{TOMORROW}," in document
    assert issued["total"] in document


def test_credits_export_their_reason_and_amount(invoke: Invoke) -> None:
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
    invoke(
        "invoice",
        "credit",
        "INV-1",
        "--amount",
        "12.00",
        "--reason",
        "damaged pallet",
    )
    document = invoke("export", "credits").stdout
    assert document.splitlines()[0] == "invoice_number,amount,currency,reason,credited_at"
    assert "INV-1,12.00," in document
    assert "damaged pallet" in document


def test_an_export_to_a_file_reports_how_many_rows(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "receipts.csv"
    result = invoke("export", "receipts", "--out", str(target))
    assert result.exit_code == 0
    assert "exported 1 receipts" in result.stdout
    assert target.read_text().splitlines()[0].startswith("number,supplier_code")
