"""The handling-kind-share report: what part of the units handled each kind is."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_both_kinds_share_the_units(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-kind-share").stdout)
    assert report["count"] == 2
    kinds = {row["kind"] for row in report["kinds"]}
    assert kinds == {"receipt", "shipment"}
    assert sum(row["share_basis_points"] for row in report["kinds"]) == 10_000


def test_a_book_with_no_handling_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "handling-kind-share")
    assert result.exit_code == 0
    assert "no handling charge has been priced yet" in result.stdout


def test_the_units_are_whole_units(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-kind-share").stdout)
    for row in report["kinds"]:
        assert row["units"] >= 1
        assert row["documents"] == 1


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "handling-kind-share")
    assert result.exit_code == 0
    assert "DOCUMENTS" in result.stdout
    assert "of the units" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "kinds.csv"
    result = invoke("report", "handling-kind-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "KIND,DOCUMENTS,UNITS,SHARE %"
