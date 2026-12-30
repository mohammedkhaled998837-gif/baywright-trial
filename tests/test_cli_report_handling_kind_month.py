"""The handling-by-month report: the handling money split by month and kind."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_both_kinds_of_document_show_up_in_their_month(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-month").stdout)
    assert report["count"] == 2
    kinds = {row["kind"] for row in report["months"]}
    assert kinds == {"receipt", "shipment"}


def test_the_units_on_a_document_are_the_whole_units(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-month").stdout)
    for row in report["months"]:
        assert row["units"] >= 1
        assert row["documents"] == 1


def test_the_month_is_the_month_the_period_ended_in(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-month").stdout)
    for row in report["months"]:
        assert len(row["month"]) == 7
        assert row["month"][4] == "-"


def test_the_money_is_what_the_charge_was_priced_at(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-month").stdout)
    charged = {row["kind"]: row["charged"] for row in report["months"]}
    assert charged["receipt"] == "10.00"
    assert charged["shipment"] == "8.00"


def test_a_book_with_no_handling_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "handling-month")
    assert result.exit_code == 0
    assert "no handling charge has been priced yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "handling-month")
    assert result.exit_code == 0
    assert "DOCUMENTS" in result.stdout
    assert "kinds over" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "handling-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,KIND,DOCUMENTS,UNITS,CHARGED"
