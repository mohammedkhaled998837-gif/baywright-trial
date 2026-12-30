"""The edges the report pages have to get right: empty books, paid customers, over-counts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke, *, number: str = "INV-1") -> str:
    """Issue a bill for a priced period and hand back its total."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            number,
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    return str(issued["total"])


def test_a_customer_who_was_billed_and_paid_is_not_idle(invoke: Invoke) -> None:
    """The idle page reads orders, bills and payments; a payment alone is activity."""
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "idle-partners").stdout)
    assert all(entry["code"] != "CUS-1" for entry in found["partners"])


def test_a_billed_customer_with_no_order_is_still_counted_as_active(invoke: Invoke) -> None:
    """A partner billed without an order of their own is not a record nobody used."""
    invoke("init")
    invoke("partner", "add", "--code", "CUS-9", "--name", "Quiet Cafe", "--role", "customer")
    found = json.loads(invoke("--json", "report", "idle-partners").stdout)
    assert any(entry["code"] == "CUS-9" for entry in found["partners"])


def test_a_count_that_finds_more_than_the_ledger_says_is_an_over(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "12")
    invoke("count", "post", "CNT-1")
    found = json.loads(
        invoke("--json", "report", "count-accuracy", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    entry = found["locations"][0]
    assert entry["over"] == 1
    assert entry["short"] == 0
    assert entry["net"] == "2"


def test_a_shrinkage_correction_keeps_the_note_somebody_left(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "7")
    invoke("count", "post", "CNT-1")
    printed = invoke("report", "shrinkage", "--from", YESTERDAY, "--to", TOMORROW)
    assert "MILK-1: count CNT-1 line 1" in printed.stdout


def test_an_order_with_no_lines_is_not_a_basket(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-9", "--customer", "CUS-1")
    found = json.loads(invoke("--json", "report", "basket").stdout)
    entry = found["customers"][0]
    assert entry["orders"] == 2
    assert entry["items"] == 1


def test_stock_on_the_dock_is_not_in_a_location_mix(invoke: Invoke) -> None:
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
        "--lot",
        "L-2",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    found = json.loads(invoke("--json", "report", "location-mix").stdout)
    assert found["count"] == 1
    assert found["locations"][0]["quantity"] == "10"


def test_a_supplier_with_two_receipts_is_averaged(invoke: Invoke) -> None:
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
        "--lot",
        "L-2",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    found = json.loads(invoke("--json", "report", "receipt-lead", "--by-supplier").stdout)
    entry = found["suppliers"][0]
    assert entry["receipts"] == 2
    assert entry["average_days"] == 0
