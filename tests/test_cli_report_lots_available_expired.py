"""The expired-but-available report: lots past their date nobody stopped."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _expired_lot(invoke: Invoke) -> None:
    """An available lot of the seeded item that went out of date years ago."""
    invoke(
        "lot",
        "add",
        "--item",
        "MILK-1",
        "--code",
        "L-9",
        "--received",
        "2019-12-01",
        "--expires",
        "2019-12-11",
    )


def test_an_expired_available_lot_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _expired_lot(invoke)
    report = json.loads(invoke("--json", "report", "lots-available-expired").stdout)
    assert report["count"] == 1
    assert report["lots"][0]["code"] == "L-9"
    assert report["lots"][0]["expired_on"] == "2019-12-11"
    result = invoke("report", "lots-available-expired")
    assert "1 available lots are past their date" in result.stdout


def test_a_lot_with_a_future_date_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "lots-available-expired")
    assert result.exit_code == 0
    assert "no available lot is past its date" in result.stdout


def test_an_expired_lot_on_hold_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _expired_lot(invoke)
    invoke("lot", "set-status", "L-9", "hold")
    result = invoke("report", "lots-available-expired")
    assert "L-9" not in result.stdout
    assert "no available lot is past its date" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _expired_lot(invoke)
    target = tmp_path / "expired.csv"
    result = invoke("report", "lots-available-expired", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT,SKU,EXPIRED ON,UNITS"
