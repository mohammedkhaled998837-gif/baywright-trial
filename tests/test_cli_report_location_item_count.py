"""The place-kinds report: how many kinds of item each place holds."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_shelf_carries_the_kinds_it_holds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "place-kinds").stdout)
    assert report["count"] >= 1
    row = report["locations"][0]
    assert row["kinds"] >= 1
    assert row["units"] >= 1


def test_an_empty_warehouse_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "place-kinds")
    assert result.exit_code == 0
    assert "nothing is on the shelves" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "place-kinds")
    assert result.exit_code == 0
    assert "KINDS" in result.stdout
    assert "holds" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "kinds.csv"
    result = invoke("report", "place-kinds", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOCATION,KINDS,UNITS"
