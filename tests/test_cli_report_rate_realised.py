"""The realised-rate report: what handling money came to per unit."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_each_kind_of_document_shows_its_realised_rate(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "realised-rate").stdout)
    assert report["count"] == 2
    kinds = {row["kind"]: row for row in report["kinds"]}
    assert set(kinds) == {"receipt", "shipment"}


def test_the_receipt_rate_is_the_card_that_was_charged(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "realised-rate").stdout)
    kinds = {row["kind"]: row for row in report["kinds"]}
    receipt = kinds["receipt"]
    assert receipt["units"] == 10
    assert receipt["per_thousand"] == "1000.00"
    shipment = kinds["shipment"]
    assert shipment["per_thousand"] == "2000.00"


def test_a_book_with_no_handling_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "realised-rate")
    assert result.exit_code == 0
    assert "no handling charge has been priced yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "realised-rate")
    assert result.exit_code == 0
    assert "PER 1000" in result.stdout
    assert "realises" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "rates.csv"
    result = invoke("report", "realised-rate", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "KIND,DOCUMENTS,UNITS,CHARGED,PER 1000"
