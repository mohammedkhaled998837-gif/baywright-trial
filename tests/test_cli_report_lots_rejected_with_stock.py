"""The stranded-lots report: rejected lots that still hold stock."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_rejected_lot_holding_stock_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    report = json.loads(invoke("--json", "report", "lots-rejected-with-stock").stdout)
    assert report["count"] == 1
    assert report["lots"][0]["code"] == "L-1"
    assert report["lots"][0]["quantity"] == "10"
    result = invoke("report", "lots-rejected-with-stock")
    assert "1 rejected lots still hold stock" in result.stdout


def test_an_available_lot_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "lots-rejected-with-stock")
    assert result.exit_code == 0
    assert "no rejected lot still holds stock" in result.stdout


def test_a_book_with_no_lot_says_none_is_stranded(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "lots-rejected-with-stock")
    assert result.exit_code == 0
    assert "no rejected lot still holds stock" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    target = tmp_path / "stranded.csv"
    result = invoke("report", "lots-rejected-with-stock", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT,SKU,UNITS"
