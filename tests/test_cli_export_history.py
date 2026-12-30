"""`bay export` on the history kinds: payments and stock movements."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_movements_export_every_move_with_its_reference(invoke: Invoke) -> None:
    seed_open_order(invoke)
    document = invoke("export", "movements").stdout
    assert document.splitlines()[0] == (
        "occurred_at,kind,item_sku,lot_code,location_code,quantity,reference"
    )
    assert "putaway,MILK-1,L-1,A-01-01,10," in document


def test_payments_export_their_bill_and_reference(invoke: Invoke) -> None:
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
    invoke("invoice", "pay", "INV-1", "--amount", "1.00", "--reference", "BANK-1")
    document = invoke("export", "payments").stdout
    assert document.splitlines()[0] == "invoice_number,amount,currency,reference,paid_at"
    assert "INV-1,1.00," in document
    assert "BANK-1" in document


def test_a_movement_export_to_a_file_reports_how_many_rows(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "moves.csv"
    result = invoke("export", "movements", "--out", str(target))
    assert result.exit_code == 0
    assert "exported" in result.stdout
    assert target.read_text().splitlines()[0].startswith("occurred_at,kind")
