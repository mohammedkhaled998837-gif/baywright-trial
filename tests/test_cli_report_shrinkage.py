"""The shrinkage page: what left without a customer, and the notes beside it."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_quiet_period_reports_nothing_lost(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "shrinkage", "--from", YESTERDAY, "--to", TOMORROW)
    assert printed.exit_code == 0
    assert "nothing left the warehouse without a customer" in printed.stdout


def test_a_count_correction_is_listed_as_a_loss(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "7")
    invoke("count", "post", "CNT-1")
    found = json.loads(
        invoke("--json", "report", "shrinkage", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert found["count"] == 1
    item = found["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["lost"] == "3"
    assert item["put_back"] == "0"
    assert item["net"] == "3"
    assert found["lost"] == "3"
    printed = invoke("report", "shrinkage", "--from", YESTERDAY, "--to", TOMORROW)
    assert "MILK-1" in printed.stdout
    assert "1 items, 3 lost in the period" in printed.stdout


def test_the_period_decides_what_is_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "7")
    invoke("count", "post", "CNT-1")
    old = json.loads(
        invoke(
            "--json",
            "report",
            "shrinkage",
            "--from",
            (TODAY - timedelta(days=60)).isoformat(),
            "--to",
            YESTERDAY,
        ).stdout
    )
    assert old["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "7")
    invoke("count", "post", "CNT-1")
    target = tmp_path / "shrinkage.csv"
    printed = invoke(
        "report", "shrinkage", "--from", YESTERDAY, "--to", TOMORROW, "--csv", str(target)
    )
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,LOST,PUT BACK,NET LOST"
    assert lines[1] == "MILK-1,Milk 1L,3,0,3"
