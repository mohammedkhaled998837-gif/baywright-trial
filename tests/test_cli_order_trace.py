"""`bay order trace`: the stock movements behind one order."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_shipped_order_shows_its_moves(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    traced = json.loads(invoke("--json", "order", "trace", "SO-1").stdout)
    kinds = {move["kind"] for move in traced["moves"]}
    assert {"pick", "shipment"} <= kinds
    assert all(move["sku"] == "MILK-1" for move in traced["moves"])
    printed = invoke("order", "trace", "SO-1")
    assert "MILK-1" in printed.stdout
    assert "moves" in printed.stdout


def test_an_order_that_never_moved_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "trace", "SO-1")
    assert result.exit_code == 0
    assert "this order has not moved any stock" in result.stdout


def test_an_unknown_order_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "trace", "SO-404")
    assert result.exit_code != 0


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    target = tmp_path / "order.csv"
    result = invoke("order", "trace", "SO-1", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,KIND,SKU,QUANTITY"
