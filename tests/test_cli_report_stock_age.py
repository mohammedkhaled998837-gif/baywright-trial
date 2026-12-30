"""The stock-age page: what has been sitting longest and when it expires."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=120)).isoformat()


def test_an_empty_warehouse_has_no_age_to_report(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "stock-age")
    assert printed.exit_code == 0
    assert "no lot is holding stock" in printed.stdout


def test_a_lot_on_the_shelf_is_dated_from_the_day_it_arrived(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "stock-age").stdout)
    assert found["count"] == 1
    entry = found["lots"][0]
    assert entry["lot"] == "L-1"
    assert entry["item"] == "MILK-1"
    assert entry["quantity"] == "10"
    assert entry["days_held"] == 0
    assert entry["expires_on"] is not None
    printed = invoke("report", "stock-age")
    assert "L-1" in printed.stdout
    assert "1 lots holding 10" in printed.stdout


def test_the_age_grows_as_the_days_pass(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "stock-age", "--as-of", LATER).stdout)
    assert found["lots"][0]["days_held"] == 120


def test_the_page_can_be_narrowed_to_the_old_stock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    fresh = json.loads(invoke("--json", "report", "stock-age", "--older-than", "90").stdout)
    assert fresh["count"] == 0
    old = json.loads(
        invoke("--json", "report", "stock-age", "--as-of", LATER, "--older-than", "90").stdout
    )
    assert old["count"] == 1


def test_a_lot_that_has_left_the_shelf_is_not_aged(invoke: Invoke) -> None:
    seed_open_order(invoke, stocked="4", ordered="4")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    found = json.loads(invoke("--json", "report", "stock-age").stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "age.csv"
    printed = invoke("report", "stock-age", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of lots" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOT,ITEM,QUANTITY,ARRIVED,DAYS HELD,EXPIRES"
    assert lines[1].startswith("L-1,MILK-1,10,")
