"""`bay report correction-churn`: how soon after writing a document it was corrected."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def _correct_a_receipt(invoke: Invoke) -> None:
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")


def test_a_same_day_correction_is_not_late(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _correct_a_receipt(invoke)
    payload = json.loads(invoke("--json", "report", "correction-churn").stdout)
    assert payload["corrections"] == 1
    row = payload["kinds"][0]
    assert row["kind"] == "receipt"
    assert row["documents"] == 1
    assert row["same_day"] == 1
    assert row["later"] == 0
    assert payload["latest_kind"] is None


def test_two_corrections_on_one_document_count_once_as_a_document(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _correct_a_receipt(invoke)
    invoke("receipt", "note", "DN-2", "--note", "rang the supplier")
    payload = json.loads(invoke("--json", "report", "correction-churn").stdout)
    row = payload["kinds"][0]
    assert row["corrections"] == 2
    assert row["documents"] == 1


def test_an_uncorrected_order_does_not_appear(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _correct_a_receipt(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    payload = json.loads(invoke("--json", "report", "correction-churn").stdout)
    kinds = {row["kind"] for row in payload["kinds"]}
    assert kinds == {"receipt"}


def test_the_page_prints_a_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _correct_a_receipt(invoke)
    printed = invoke("report", "correction-churn")
    assert "receipt" in printed.stdout
    assert "1 corrections read" in printed.stdout


def test_nothing_corrected_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "correction-churn")
    assert "no document has been corrected" in printed.stdout
