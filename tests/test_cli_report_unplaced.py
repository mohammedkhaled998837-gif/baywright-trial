"""The dock page: what came in and has not been put away."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=5)).isoformat()


def received_but_not_placed(invoke: Invoke) -> None:
    """A second delivery that is posted to stock and left on the dock."""
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    line = invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "6",
        "--lot",
        "L-2",
        "--expires",
        "2027-01-15",
    )
    assert line.exit_code == 0, line.stderr
    posted = invoke("receipt", "post", "DN-2")
    assert posted.exit_code == 0, posted.stderr


def test_a_put_away_warehouse_has_nothing_on_the_dock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "unplaced")
    assert printed.exit_code == 0
    assert "nothing is waiting on the dock" in printed.stdout


def test_stock_left_on_the_dock_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    received_but_not_placed(invoke)
    found = json.loads(invoke("--json", "report", "unplaced").stdout)
    assert found["count"] == 1
    entry = found["lines"][0]
    assert entry["sku"] == "MILK-1"
    assert entry["lot"] == "L-2"
    assert entry["quantity"] == "6"
    assert entry["days_waiting"] == 0
    printed = invoke("report", "unplaced")
    assert "L-2" in printed.stdout
    assert "1 lines waiting" in printed.stdout


def test_the_wait_grows_and_can_be_filtered(invoke: Invoke) -> None:
    seed_open_order(invoke)
    received_but_not_placed(invoke)
    aged = json.loads(invoke("--json", "report", "unplaced", "--as-of", LATER).stdout)
    assert aged["lines"][0]["days_waiting"] == 5
    fresh = json.loads(
        invoke("--json", "report", "unplaced", "--as-of", LATER, "--older-than", "30").stdout
    )
    assert fresh["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    received_but_not_placed(invoke)
    target = tmp_path / "dock.csv"
    printed = invoke("report", "unplaced", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of dock lines" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,LOT,QUANTITY,ARRIVED,DAYS WAITING"
    assert lines[1].startswith("MILK-1,Milk 1L,L-2,6,")
