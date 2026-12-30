"""The untraceable-lots report: lots that arrived from nobody."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_lot_with_a_supplier_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "lots-no-supplier")
    assert result.exit_code == 0
    assert "every live lot names its supplier" in result.stdout


def test_a_lot_with_no_supplier_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-7", "--expires", "2027-01-01")
    report = json.loads(invoke("--json", "report", "lots-no-supplier").stdout)
    assert report["count"] == 1
    assert report["lots"][0]["code"] == "L-7"
    assert report["lots"][0]["sku"] == "MILK-1"
    result = invoke("report", "lots-no-supplier")
    assert "1 live lots name no supplier" in result.stdout


def test_a_rejected_lot_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-7", "--expires", "2027-01-01")
    invoke("lot", "set-status", "L-7", "rejected")
    result = invoke("report", "lots-no-supplier")
    assert "L-7" not in result.stdout
    assert "every live lot names its supplier" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-7", "--expires", "2027-01-01")
    target = tmp_path / "lots.csv"
    result = invoke("report", "lots-no-supplier", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT,SKU,RECEIVED AT"
