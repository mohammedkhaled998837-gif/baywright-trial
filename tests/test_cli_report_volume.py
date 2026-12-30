"""The handling-volume report: how many documents, and what each one earned."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()


def test_the_documents_are_gathered_by_kind(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-volume").stdout)
    kinds = {row["key"] for row in report["rows"]}
    assert kinds == {"receipt", "shipment"}
    assert report["count"] == 2


def test_the_average_is_the_money_over_the_documents(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-volume").stdout)
    for row in report["rows"]:
        charged = round(float(row["charged"]) * 100)
        each = round(float(row["each"]) * 100)
        assert each == round(charged / row["documents"])


def test_a_month_is_the_month_the_period_started_in(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "handling-volume", "--by-month").stdout)
    assert report["count"] == 1
    assert report["rows"][0]["key"] == YESTERDAY[:7]
    assert report["rows"][0]["documents"] == 2


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "handling-volume")
    assert result.exit_code == 0
    assert "KIND" in result.stdout
    assert "documents," in result.stdout
    assert "charged" in result.stdout


def test_an_empty_book_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "handling-volume")
    assert result.exit_code == 0
    assert "no handling charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "volume.csv"
    result = invoke("report", "handling-volume", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "KIND,DOCUMENTS,QUANTITY,CHARGED,EACH"
    assert "receipt" in text
