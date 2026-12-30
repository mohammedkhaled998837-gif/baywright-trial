"""The handling-share report: how the handling money divides between arrivals and departures."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_the_two_kinds_are_two_rows(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-share").stdout)
    assert report["count"] == 2
    assert {row["kind"] for row in report["kinds"]} == {"receipt", "shipment"}


def test_the_shares_add_up_to_the_book(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-share").stdout)
    total = sum(round(float(row["charged"]) * 100) for row in report["kinds"])
    for row in report["kinds"]:
        charged = round(float(row["charged"]) * 100)
        assert row["share_basis_points"] == round(charged * 10_000 / total)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "handling-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "most of the money is" in result.stdout


def test_a_book_with_no_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "handling-share")
    assert result.exit_code == 0
    assert "no handling charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "share.csv"
    result = invoke("report", "handling-share", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "KIND,DOCUMENTS,CHARGED,SHARE %"
    assert "receipt" in text
