"""The held-lots report: lots on hold that still hold stock."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_held_lot_holding_stock_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "hold")
    report = json.loads(invoke("--json", "report", "lots-held-with-stock").stdout)
    assert report["count"] == 1
    assert report["lots"][0]["code"] == "L-1"
    assert report["lots"][0]["quantity"] == "10"
    result = invoke("report", "lots-held-with-stock")
    assert "1 held lots still hold stock" in result.stdout


def test_an_available_lot_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "lots-held-with-stock")
    assert result.exit_code == 0
    assert "no held lot still holds stock" in result.stdout


def test_a_rejected_lot_is_not_a_hold(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    result = invoke("report", "lots-held-with-stock")
    assert "L-1" not in result.stdout
    assert "no held lot still holds stock" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "hold")
    target = tmp_path / "held.csv"
    result = invoke("report", "lots-held-with-stock", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT,SKU,UNITS"
