"""The staged-stock report: units waiting in staging."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_picked_order_leaves_stock_in_staging(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    report = json.loads(invoke("--json", "report", "stock-in-staging").stdout)
    assert report["count"] == 1
    assert report["stock"][0]["sku"] == "MILK-1"
    assert report["stock"][0]["places"] == 1
    result = invoke("report", "stock-in-staging")
    assert "1 items are sitting in staging" in result.stdout


def test_a_book_with_nothing_picked_says_staging_is_empty(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "stock-in-staging")
    assert result.exit_code == 0
    assert "nothing is sitting in staging" in result.stdout


def test_a_shipped_order_takes_the_stock_out(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    result = invoke("report", "stock-in-staging")
    assert "MILK-1" not in result.stdout
    assert "nothing is sitting in staging" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    target = tmp_path / "staging.csv"
    result = invoke("report", "stock-in-staging", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,PLACES"
