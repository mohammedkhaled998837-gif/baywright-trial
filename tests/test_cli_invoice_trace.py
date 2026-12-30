"""`bay invoice trace`: every payment and credit against one bill."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def _issued(invoke: Invoke) -> str:
    """A priced period issued as one bill, and its total."""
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
    total = issued["total"]
    assert isinstance(total, str)
    return total


def test_a_bill_with_a_payment_shows_it_and_the_balance(invoke: Invoke) -> None:
    total = _issued(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", "1.00", "--reference", "BANK-1")
    traced = json.loads(invoke("--json", "invoice", "trace", "INV-1").stdout)
    assert traced["total"] == total
    assert traced["entries"][0]["kind"] == "payment"
    assert traced["entries"][0]["reference"] == "BANK-1"
    assert traced["balance"] == f"{float(total) - 1.0:.2f}"
    printed = invoke("invoice", "trace", "INV-1")
    assert "BANK-1" in printed.stdout
    assert "balance" in printed.stdout


def test_a_bill_with_a_credit_shows_it_as_a_reduction(invoke: Invoke) -> None:
    _issued(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "damaged pallet")
    traced = json.loads(invoke("--json", "invoice", "trace", "INV-1").stdout)
    credit = [entry for entry in traced["entries"] if entry["kind"] == "credit"][0]
    assert credit["amount"] == "-2.00"
    assert credit["reference"] == "damaged pallet"


def test_a_bill_with_nothing_against_it_says_so(invoke: Invoke) -> None:
    _issued(invoke)
    result = invoke("invoice", "trace", "INV-1")
    assert result.exit_code == 0
    assert "nothing paid or credited against it" in result.stdout


def test_an_unknown_bill_is_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("invoice", "trace", "INV-404")
    assert result.exit_code != 0


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    _issued(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    target = tmp_path / "trace.csv"
    result = invoke("invoice", "trace", "INV-1", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,KIND,AMOUNT,REFERENCE"
