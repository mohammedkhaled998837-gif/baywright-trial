"""`bay report draft-counts`: the counts opened and never finished."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_an_open_count_is_listed_with_its_progress(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    payload = json.loads(invoke("--json", "report", "draft-counts").stdout)
    count = payload["counts"][0]
    assert count["place"] == "A-01-01"
    assert count["lines"] == 1
    assert count["counted"] == 0
    assert payload["lines"] == 1
    assert payload["ready"] == 0
    printed = invoke("report", "draft-counts")
    assert "1 counts still open" in printed.stdout


def test_a_count_with_every_line_counted_is_ready_to_post(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "10")
    payload = json.loads(invoke("--json", "report", "draft-counts").stdout)
    assert payload["ready"] == 1
    assert payload["counts"][0]["counted"] == 1
    assert payload["lines"] == 0


def test_a_posted_count_is_not_a_draft(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "10")
    invoke("count", "post", "CNT-1")
    printed = invoke("report", "draft-counts")
    assert "no count is open" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    written = invoke("report", "draft-counts", "--csv", "-")
    assert written.stdout.splitlines()[0] == "COUNT,PLACE,OPENED,DAYS,COUNTED,LINES"
    assert ",A-01-01," in written.stdout
