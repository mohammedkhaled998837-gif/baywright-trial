"""`bay report cancel-share`: which customers keep cancelling."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_cancelled_order_is_counted_against_its_customer(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "cancel", "SO-1")
    payload = json.loads(invoke("--json", "report", "cancel-share").stdout)
    row = payload["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["orders"] == 1
    assert row["cancelled"] == 1
    assert row["share"] == 100
    printed = invoke("report", "cancel-share")
    assert "1 of 1 orders cancelled by 1 customers" in printed.stdout


def test_a_customer_who_never_cancels_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "cancel-share")
    assert "no customer cancelled an order" in printed.stdout


def test_the_share_counts_orders_not_value(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "cancel", "SO-1")
    payload = json.loads(invoke("--json", "report", "cancel-share").stdout)
    row = payload["customers"][0]
    assert row["orders"] == 2
    assert row["cancelled"] == 1
    assert row["share"] == 50


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "cancel", "SO-1")
    written = invoke("report", "cancel-share", "--csv", "-")
    assert written.stdout.splitlines()[0] == "CUSTOMER,ORDERS,CANCELLED,SHARE"
    assert written.stdout.splitlines()[1] == "CUS-1,1,1,100%"
