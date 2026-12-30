"""The open-ended-holds report: customers held with no review date."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_hold_with_a_review_date_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue", "--review-on", "2026-04-01")
    result = invoke("report", "partners-hold-no-review")
    assert result.exit_code == 0
    assert "every hold has a day to look at it again" in result.stdout


def test_a_hold_with_no_review_date_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    report = json.loads(invoke("--json", "report", "partners-hold-no-review").stdout)
    assert report["count"] == 1
    assert report["holds"][0]["code"] == "CUS-1"
    assert report["holds"][0]["reason"] == "overdue"
    result = invoke("report", "partners-hold-no-review")
    assert "1 holds have no review date" in result.stdout


def test_a_released_hold_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    invoke("partner", "release", "CUS-1")
    result = invoke("report", "partners-hold-no-review")
    assert "CUS-1" not in result.stdout
    assert "every hold has a day to look at it again" in result.stdout


def test_a_book_with_no_hold_says_every_hold_has_a_day(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-hold-no-review")
    assert result.exit_code == 0
    assert "every hold has a day to look at it again" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    target = tmp_path / "holds.csv"
    result = invoke("report", "partners-hold-no-review", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,HELD AT,REASON"
