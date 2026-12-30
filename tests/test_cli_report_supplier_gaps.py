"""`bay report supplier-gaps`: suppliers we take deliveries from and cannot ring."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_supplier_without_a_number_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "supplier-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["deliveries"] == 1
    gap = payload["suppliers"][0]
    assert gap["code"] == "SUP-1"
    assert gap["deliveries"] == 1
    printed = invoke("report", "supplier-gaps")
    assert "1 suppliers cannot be rung, 1 deliveries between them" in printed.stdout


def test_a_recorded_number_takes_the_supplier_off(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "supplier-gaps").stdout)
    assert payload["suppliers"] == []
    printed = invoke("report", "supplier-gaps")
    assert "every supplier we have taken a delivery from can be rung" in printed.stdout


def test_a_draft_receipt_is_not_a_delivery(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    payload = json.loads(invoke("--json", "report", "supplier-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["suppliers"][0]["deliveries"] == 1


def test_two_receipts_from_one_supplier_count_together(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    payload = json.loads(invoke("--json", "report", "supplier-gaps").stdout)
    assert len(payload["suppliers"]) == 1
    assert payload["suppliers"][0]["deliveries"] == 2


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "supplier-gaps", "--csv", "-")
    assert written.stdout.splitlines()[0] == "CODE,NAME,DELIVERIES,LAST"
    assert "SUP-1,Nile Dairy" in written.stdout
