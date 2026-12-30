"""`bay location ledger`: every movement in and out of one place."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_location_shows_its_moves_and_balance(invoke: Invoke) -> None:
    seed_open_order(invoke)
    shown = json.loads(invoke("--json", "location", "ledger", "A-01-01").stdout)
    assert shown["count"] >= 1
    assert shown["moves"][-1]["balance_after"] == "10"
    assert shown["moves"][-1]["quantity"] == "10"
    printed = invoke("location", "ledger", "A-01-01")
    assert "BALANCE" in printed.stdout
    assert "moves" in printed.stdout


def test_a_location_with_no_move_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("location", "ledger", "STAGE-1")
    assert result.exit_code == 0
    assert "this location has not moved anything" in result.stdout


def test_an_unknown_location_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("location", "ledger", "Z-99-99")
    assert result.exit_code != 0


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "place.csv"
    result = invoke("location", "ledger", "A-01-01", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,KIND,QUANTITY,BALANCE"
