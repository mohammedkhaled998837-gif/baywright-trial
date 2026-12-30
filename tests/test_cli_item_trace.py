"""`bay item trace`: every document naming one item."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_shows_its_receipt_order_and_lot(invoke: Invoke) -> None:
    seed_open_order(invoke)
    traced = json.loads(invoke("--json", "item", "trace", "MILK-1").stdout)
    kinds = {document["kind"] for document in traced["documents"]}
    assert kinds == {"receipt", "order", "lot"}
    numbers = {document["number"] for document in traced["documents"]}
    assert {"DN-1", "SO-1", "L-1"} <= numbers
    printed = invoke("item", "trace", "MILK-1")
    assert "DN-1" in printed.stdout
    assert "documents name this item" in printed.stdout


def test_an_item_with_no_document_says_so(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    result = invoke("item", "trace", "SOAP-1")
    assert result.exit_code == 0
    assert "no document names this item" in result.stdout


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("item", "trace", "NOPE-1")
    assert result.exit_code != 0


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "trace.csv"
    result = invoke("item", "trace", "MILK-1", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "KIND,NUMBER,AT"
