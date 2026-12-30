"""The count-accuracy page: which shelves keep disagreeing with the ledger."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_short_count(invoke: Invoke, *, number: str = "CNT-1", found: str = "7") -> None:
    """Count the seeded shelf and find less than the ledger holds."""
    invoke("count", "open", "--number", number, "--location", "A-01-01")
    invoke("count", "record", number, "--item", "MILK-1", "--lot", "L-1", "--counted", found)
    invoke("count", "post", number)


def test_a_quiet_period_has_nothing_to_report(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW)
    assert printed.exit_code == 0
    assert "no count was posted in this period" in printed.stdout


def test_a_short_count_makes_the_location_less_accurate(invoke: Invoke) -> None:
    seed_open_order(invoke)
    a_short_count(invoke)
    found = json.loads(
        invoke("--json", "report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert found["count"] == 1
    entry = found["locations"][0]
    assert entry["location"] == "A-01-01"
    assert entry["counts"] == 1
    assert entry["lines"] == 1
    assert entry["short"] == 1
    assert entry["over"] == 0
    assert entry["net"] == "-3"
    assert entry["accuracy"] == 0.0
    printed = invoke("report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW)
    assert "A-01-01" in printed.stdout
    assert "the worst is A-01-01 at 0.0%" in printed.stdout


def test_a_count_that_agrees_keeps_the_location_accurate(invoke: Invoke) -> None:
    seed_open_order(invoke)
    a_short_count(invoke, found="10")
    found = json.loads(
        invoke("--json", "report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    entry = found["locations"][0]
    assert entry["short"] == 0
    assert entry["net"] == "0"
    assert entry["accuracy"] == 1.0


def test_the_period_decides_what_is_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    a_short_count(invoke)
    old = json.loads(
        invoke(
            "--json",
            "report",
            "count-accuracy",
            "--from",
            (TODAY - timedelta(days=60)).isoformat(),
            "--to",
            YESTERDAY,
        ).stdout
    )
    assert old["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    a_short_count(invoke)
    target = tmp_path / "accuracy.csv"
    printed = invoke(
        "report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW, "--csv", str(target)
    )
    assert printed.exit_code == 0
    assert "wrote 1 rows of locations" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOCATION,COUNTS,LINES,SHORT,OVER,NET,ACCURACY"
    assert lines[1] == "A-01-01,1,1,1,0,-3,0.0%"
