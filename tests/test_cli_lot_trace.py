"""`bay lot trace`: every movement of one lot."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_received_lot_shows_its_moves(invoke: Invoke) -> None:
    seed_open_order(invoke)
    traced = json.loads(invoke("--json", "lot", "trace", "L-1").stdout)
    assert traced["count"] >= 1
    assert traced["moves"][0]["kind"] == "putaway"
    assert traced["moves"][0]["quantity"] == "10"
    assert ":" in traced["moves"][0]["reference"]
    printed = invoke("lot", "trace", "L-1")
    assert "putaway" in printed.stdout
    assert "moves" in printed.stdout


def test_a_lot_with_no_move_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-9", "--expires", "2027-06-01")
    result = invoke("lot", "trace", "L-9")
    assert result.exit_code == 0
    assert "this lot has not moved" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "trace.csv"
    result = invoke("lot", "trace", "L-1", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,KIND,QUANTITY,REFERENCE"
