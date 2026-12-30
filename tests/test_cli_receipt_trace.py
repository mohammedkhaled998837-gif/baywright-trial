"""`bay receipt trace`: what a receipt claims against what it actually moved."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_posted_receipt_traces_its_line_and_its_move(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "receipt", "trace", "DN-1").stdout)
    assert payload["number"] == "DN-1"
    assert payload["supplier"] == "SUP-1"
    assert payload["posted"] is True
    assert payload["lines"][0]["sku"] == "MILK-1"
    assert payload["lines"][0]["lot"] == "L-1"
    assert payload["moves"]
    assert payload["balanced"] is True
    assert payload["claimed"] == payload["moved"]
    assert payload["putaways"]
    assert payload["places"] == ["A-01-01"]


def test_the_page_names_the_place_the_stock_went(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("receipt", "trace", "DN-1")
    assert "DN-1 from SUP-1, posted" in printed.stdout
    assert "MILK-1" in printed.stdout
    assert "A-01-01" in printed.stdout
    assert "put away to A-01-01" in printed.stdout
    assert "matches" in printed.stdout


def test_a_draft_receipt_has_moved_nothing(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "4",
        "--expires",
        "2027-01-15",
    )
    payload = json.loads(invoke("--json", "receipt", "trace", "DN-2").stdout)
    assert payload["posted"] is False
    assert payload["moves"] == []
    assert payload["putaways"] == []
    assert payload["moved"] == "0"
    assert payload["balanced"] is False
    printed = invoke("receipt", "trace", "DN-2")
    assert "has not moved any stock" in printed.stdout
    assert "does not match" in printed.stdout


def test_a_receipt_with_no_lines_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-3", "--supplier", "SUP-1")
    printed = invoke("receipt", "trace", "DN-3")
    assert "this receipt has no lines" in printed.stdout


def test_an_unknown_receipt_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "trace", "DN-404")
    assert result.exit_code != 0
