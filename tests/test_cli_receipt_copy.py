"""`bay receipt copy`: the same delivery note as a new draft."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_copy_carries_the_supplier_and_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    copied = json.loads(invoke("--json", "receipt", "copy", "DN-1", "--number", "DN-2").stdout)
    assert copied["number"] == "DN-2"
    assert copied["source"] == "DN-1"
    assert copied["lines"] == 1
    shown = json.loads(invoke("--json", "receipt", "show", "DN-2").stdout)
    assert shown["receipt"]["status"] == "draft"
    assert shown["lines"][0]["lot_code"] == "L-1"
    assert shown["lines"][0]["quantity"] == "10"


def test_a_copy_takes_an_expected_date(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "copy", "DN-1", "--number", "DN-2", "--expected", "2027-02-01")
    shown = json.loads(invoke("--json", "receipt", "show", "DN-2").stdout)
    assert shown["receipt"]["expected_at"].startswith("2027-02-01")


def test_a_copy_is_a_draft_that_moved_nothing(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "copy", "DN-1", "--number", "DN-2")
    unannounced = json.loads(invoke("--json", "report", "receipts-no-expected").stdout)
    assert [row["number"] for row in unannounced["receipts"]] == ["DN-2"]


def test_a_number_already_used_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "copy", "DN-1", "--number", "DN-1")
    assert result.exit_code != 0


def test_the_copy_says_what_it_did(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "copy", "DN-1", "--number", "DN-2")
    assert result.exit_code == 0
    assert "copied 1 lines from DN-1 into DN-2" in result.stdout
