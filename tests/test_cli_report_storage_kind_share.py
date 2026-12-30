"""The storage-kind report: how the rent divides between kinds of place."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_the_rent_lands_on_the_kind_of_place_it_came_from(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-kind").stdout)
    assert report["count"] == 1
    row = report["kinds"][0]
    assert row["kind"] == "pick"
    assert row["charges"] == 1
    assert row["share_basis_points"] == 10_000


def test_the_share_is_the_whole_when_one_kind_holds_all_the_rent(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-kind").stdout)
    assert sum(row["share_basis_points"] for row in report["kinds"]) == 10_000


def test_a_book_with_no_rent_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "storage-kind")
    assert result.exit_code == 0
    assert "no storage charge has been priced yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "storage-kind")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "most of the rent is pick" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "kinds.csv"
    result = invoke("report", "storage-kind", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "KIND,CHARGES,CHARGED,SHARE %"
