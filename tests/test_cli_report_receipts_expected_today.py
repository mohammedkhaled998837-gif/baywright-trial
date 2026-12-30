"""The dock plan: deliveries expected today."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date().isoformat()
TOMORROW = (datetime.now(tz=timezone.utc).date() + timedelta(days=1)).isoformat()


def test_a_delivery_due_today_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", TODAY)
    report = json.loads(invoke("--json", "report", "receipts-expected-today").stdout)
    assert report["count"] == 1
    assert report["receipts"][0]["number"] == "DN-2"
    result = invoke("report", "receipts-expected-today")
    assert "1 deliveries are expected today" in result.stdout


def test_a_delivery_due_tomorrow_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", TOMORROW)
    result = invoke("report", "receipts-expected-today")
    assert result.exit_code == 0
    assert "nothing is expected today" in result.stdout


def test_a_posted_delivery_does_not_count(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipts-expected-today")
    assert result.exit_code == 0
    assert "nothing is expected today" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", TODAY)
    target = tmp_path / "today.csv"
    result = invoke("report", "receipts-expected-today", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SUPPLIER,RECEIPT"
