"""`bay report count-post-lag`: how long a count waited to post."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_posted_count_has_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "10")
    invoke("count", "post", "CNT-1")
    payload = json.loads(invoke("--json", "report", "count-post-lag").stdout)
    count = payload["counts"][0]
    assert count["number"] == "CNT-1"
    assert count["posted_at"] is not None
    assert count["minutes"] >= 0
    assert payload["waiting"] == 0
    printed = invoke("report", "count-post-lag")
    assert "1 counts, 0 still open" in printed.stdout


def test_an_open_count_is_counted_as_waiting(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    payload = json.loads(invoke("--json", "report", "count-post-lag").stdout)
    assert payload["waiting"] == 1
    assert payload["counts"][0]["minutes"] is None


def test_a_cancelled_count_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "cancel", "CNT-1")
    payload = json.loads(invoke("--json", "report", "count-post-lag").stdout)
    assert payload["counts"] == []


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    written = invoke("report", "count-post-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "COUNT,OPENED,POSTED,MINUTES"
    assert written.stdout.splitlines()[1].startswith("CNT-1,")


def test_no_count_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "count-post-lag")
    assert "no count has been opened yet" in printed.stdout
