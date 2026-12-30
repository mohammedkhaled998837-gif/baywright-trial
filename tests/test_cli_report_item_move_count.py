"""The item-movement report: how many times each item was touched."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_item_that_moved_is_listed_with_its_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "item-moves").stdout)
    assert report["count"] >= 1
    row = report["items"][0]
    assert row["sku"] == "MILK-1"
    assert row["moves"] >= 1
    assert row["share_basis_points"] == 10_000


def test_a_book_with_no_move_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "item-moves")
    assert result.exit_code == 0
    assert "no stock has moved yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "item-moves")
    assert result.exit_code == 0
    assert "MOVES" in result.stdout
    assert "of the handling" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "moves.csv"
    result = invoke("report", "item-moves", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,MOVES,SHARE %"
