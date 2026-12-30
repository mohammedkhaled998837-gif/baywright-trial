"""The order-notice report: how much notice each order gave."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
TODAY_TEXT = TODAY.isoformat()
NEXT_WEEK = (TODAY + timedelta(days=9)).isoformat()


def an_order_for(invoke: Invoke, *, number: str, day: str) -> None:
    """One order asked for a day, after the shelf and the partners exist."""
    seed_open_order(invoke)
    invoke("order", "add", "--number", number, "--customer", "CUS-1", "--requested", day)


def test_an_order_asked_for_today_is_short_notice(invoke: Invoke) -> None:
    an_order_for(invoke, number="SO-2", day=TODAY_TEXT)
    report = json.loads(invoke("--json", "report", "order-lead").stdout)
    assert report["count"] >= 1
    bands = {row["band"]: row for row in report["bands"]}
    assert bands["same day or less"]["orders"] >= 1


def test_an_order_asked_for_next_week_is_long_notice(invoke: Invoke) -> None:
    an_order_for(invoke, number="SO-2", day=NEXT_WEEK)
    report = json.loads(invoke("--json", "report", "order-lead").stdout)
    bands = {row["band"]: row for row in report["bands"]}
    assert bands["a week or more"]["orders"] >= 1


def test_the_shares_add_up_to_the_whole(invoke: Invoke) -> None:
    an_order_for(invoke, number="SO-2", day=TODAY_TEXT)
    report = json.loads(invoke("--json", "report", "order-lead").stdout)
    assert sum(row["share_basis_points"] for row in report["bands"]) == 10_000


def test_a_book_with_no_dated_order_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "order-lead")
    assert result.exit_code == 0
    assert "no order has been asked for a day yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    an_order_for(invoke, number="SO-2", day=TODAY_TEXT)
    result = invoke("report", "order-lead")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "asked for within a day" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_order_for(invoke, number="SO-2", day=TODAY_TEXT)
    target = tmp_path / "notice.csv"
    result = invoke("report", "order-lead", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "NOTICE,ORDERS,SHARE %"
