"""The item-yield report: which items the storage money comes from."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_the_charged_item_is_one_row(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "item-yield").stdout)
    assert report["count"] == 1
    row = report["items"][0]
    assert row["item"] == "MILK-1"
    assert float(row["charged"]) > 0


def test_the_yield_is_the_money_per_thousand_unit_days(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "item-yield").stdout)
    row = report["items"][0]
    days = round(float(row["unit_days"]) * 1000)
    charged = round(float(row["charged"]) * 100)
    assert round(float(row["per_thousand"]) * 100) == round(charged * 1000 * 1000 / days)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "item-yield")
    assert result.exit_code == 0
    assert "ITEM" in result.stdout
    assert "the best earner is MILK-1" in result.stdout


def test_a_book_with_no_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "item-yield")
    assert result.exit_code == 0
    assert "no storage charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "items.csv"
    result = invoke("report", "item-yield", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "ITEM,CHARGES,UNIT-DAYS,CHARGED,PER 1000"
    assert "MILK-1" in text
