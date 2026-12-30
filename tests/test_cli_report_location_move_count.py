"""The place-traffic report: how many movements each place saw."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_place_that_moved_is_listed_with_its_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "place-traffic").stdout)
    assert report["count"] >= 1
    row = report["locations"][0]
    assert row["moves"] >= 1
    assert row["share_basis_points"] == 10_000


def test_a_book_with_no_move_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "place-traffic")
    assert result.exit_code == 0
    assert "no stock has moved yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "place-traffic")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the traffic" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "traffic.csv"
    result = invoke("report", "place-traffic", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOCATION,MOVES,SHARE %"
