"""Handling charges: the work of receiving and shipping, priced from documents."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def seed_receipt(invoke: Invoke, *, quantity: str = "10") -> None:
    """A posted receipt, which is the document a receiving charge comes from."""
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-1", "--item", "MILK-1", "--quantity", quantity)
    invoke("receipt", "post", "DN-1")


def test_a_rate_is_set_and_listed(invoke: Invoke) -> None:
    invoke("init")
    set_result = invoke(
        "handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", YESTERDAY
    )
    assert set_result.exit_code == 0
    assert "handling rate for receipt is 0.25 USD per unit" in set_result.stdout
    listed = json.loads(invoke("--json", "handling", "rate", "list").stdout)
    assert listed["count"] == 1
    assert listed["rates"][0]["cents_per_unit"] == 25


def test_a_posted_receipt_is_billed_per_unit(invoke: Invoke) -> None:
    seed_receipt(invoke, quantity="10")
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", YESTERDAY)
    billed = json.loads(
        invoke("--json", "handling", "run", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert billed["count"] == 1
    assert billed["charges"][0]["document_kind"] == "receipt"
    assert billed["charges"][0]["quantity"] == "10.000"
    assert billed["charges"][0]["amount"] == "2.50"


def test_a_shipped_order_is_billed_for_shipping(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    billed = json.loads(
        invoke("--json", "handling", "run", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert billed["count"] == 1
    assert billed["charges"][0]["document_kind"] == "shipment"
    assert billed["charges"][0]["amount"] == "2.00"


def test_the_same_period_cannot_be_billed_twice(invoke: Invoke) -> None:
    seed_receipt(invoke)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", YESTERDAY)
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    again = invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    assert again.exit_code == 1
    assert "overlaps one already billed" in again.stderr


def test_a_period_with_no_documents_bills_nothing(invoke: Invoke) -> None:
    """A window before anything happened is a valid period with nothing in it."""
    seed_receipt(invoke)
    long_ago = (TODAY - timedelta(days=60)).isoformat()
    before = (TODAY - timedelta(days=59)).isoformat()
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", long_ago)
    result = invoke("handling", "run", "--from", long_ago, "--to", before)
    assert result.exit_code == 0
    assert result.stdout.strip() == "nothing to bill for this period"


def test_the_charges_can_be_listed(invoke: Invoke) -> None:
    seed_receipt(invoke)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", YESTERDAY)
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    shown = json.loads(invoke("--json", "handling", "show").stdout)
    assert shown["count"] == 1
    assert shown["charges"][0]["amount"] == "2.50"
