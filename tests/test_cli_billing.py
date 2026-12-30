"""The billing commands: a tariff, the run that prices a period, and the bill."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = TODAY - timedelta(days=1)
# The period has to cover the instant the test puts the stock away, so it runs to
# the start of tomorrow rather than the start of today.
TOMORROW = TODAY + timedelta(days=1)


def seed_stock(invoke: Invoke) -> None:
    """Ten units of one lot, put away into a pick location."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "30")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "MILK-1",
        "--quantity",
        "10",
        "--lot",
        "L-1",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-1")
    invoke("putaway", "place", "--item", "MILK-1", "--quantity", "10", "--lot", "L-1")


def test_a_rate_is_set_and_then_listed(invoke: Invoke) -> None:
    invoke("init")
    set_result = invoke(
        "billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", "2026-03-01"
    )
    assert set_result.exit_code == 0
    assert set_result.stdout.strip() == (
        "storage rate for pick is 0.05 USD per unit per day from 2026-03-01"
    )
    listed = json.loads(invoke("--json", "billing", "rate", "list").stdout)
    assert listed["count"] == 1
    assert listed["rates"][0]["cents_per_unit_day"] == 5
    assert listed["rates"][0]["currency"] == "USD"


def test_a_second_rate_for_the_same_day_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", "2026-03-01")
    again = invoke(
        "billing", "rate", "set", "--kind", "pick", "--rate", "0.07", "--from", "2026-03-01"
    )
    assert again.exit_code != 0
    assert "already has a rate" in again.stderr


def test_a_bad_date_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke(
        "billing", "rate", "set", "--kind", "pick", "--rate", "0.05", "--from", "1 March"
    )
    assert result.exit_code != 0
    assert "YYYY-MM-DD" in result.stderr


def test_a_run_bills_the_stock_that_was_placed(invoke: Invoke) -> None:
    seed_stock(invoke)
    invoke(
        "billing",
        "rate",
        "set",
        "--kind",
        "pick",
        "--rate",
        "1.00",
        "--from",
        YESTERDAY.isoformat(),
    )
    result = invoke(
        "--json", "billing", "run", "--from", YESTERDAY.isoformat(), "--to", TOMORROW.isoformat()
    )
    assert result.exit_code == 0
    billed = json.loads(result.stdout)
    assert billed["count"] == 1
    assert billed["currency"] == "USD"
    charge = billed["charges"][0]
    assert float(charge["quantity_days"]) > 0
    assert float(charge["amount"]) > 0


def test_the_same_period_cannot_be_billed_twice(invoke: Invoke) -> None:
    seed_stock(invoke)
    invoke(
        "billing",
        "rate",
        "set",
        "--kind",
        "pick",
        "--rate",
        "1.00",
        "--from",
        YESTERDAY.isoformat(),
    )
    invoke("billing", "run", "--from", YESTERDAY.isoformat(), "--to", TOMORROW.isoformat())
    again = invoke("billing", "run", "--from", YESTERDAY.isoformat(), "--to", TOMORROW.isoformat())
    assert again.exit_code != 0
    assert "already billed" in again.stderr


def test_a_run_with_no_placed_stock_says_so(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "billing",
        "rate",
        "set",
        "--kind",
        "pick",
        "--rate",
        "1.00",
        "--from",
        YESTERDAY.isoformat(),
    )
    result = invoke("billing", "run", "--from", YESTERDAY.isoformat(), "--to", TOMORROW.isoformat())
    assert result.exit_code == 0
    assert result.stdout.strip() == "nothing to bill for this period"


def test_show_lists_the_charges_with_the_codes_an_operator_reads(invoke: Invoke) -> None:
    seed_stock(invoke)
    invoke(
        "billing",
        "rate",
        "set",
        "--kind",
        "pick",
        "--rate",
        "1.00",
        "--from",
        YESTERDAY.isoformat(),
    )
    invoke("billing", "run", "--from", YESTERDAY.isoformat(), "--to", TOMORROW.isoformat())
    table = invoke("billing", "show")
    assert table.exit_code == 0
    assert "A-01-01" in table.stdout
    assert "MILK-1" in table.stdout
    shown = json.loads(invoke("--json", "billing", "show").stdout)
    assert shown["count"] == 1
    assert shown["charges"][0]["currency"] == "USD"


def test_a_tariff_can_be_split_into_blocks(invoke: Invoke) -> None:
    """The first block pays its own price and the open block prices the rest."""
    invoke("init")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "0.10", "--from", "2026-03-01")
    first = invoke(
        "billing",
        "rate",
        "tier",
        "--kind",
        "pick",
        "--from",
        "2026-03-01",
        "--up-to",
        "100",
        "--rate",
        "0.05",
    )
    assert first.exit_code == 0, first.stderr
    assert first.stdout.strip() == (
        "storage tier for pick: the first 100 unit-days at 0.05 USD per unit per day"
    )
    rest = invoke(
        "--json",
        "billing",
        "rate",
        "tier",
        "--kind",
        "pick",
        "--from",
        "2026-03-01",
        "--rate",
        "0.10",
    )
    assert rest.exit_code == 0, rest.stderr
    assert json.loads(rest.stdout)["up_to"] is None
    assert json.loads(rest.stdout)["cents_per_unit_day"] == 10


def test_a_tier_without_a_rate_is_refused(invoke: Invoke) -> None:
    """A block belongs to a dated tariff, so the tariff has to exist first."""
    invoke("init")
    result = invoke(
        "billing", "rate", "tier", "--kind", "pick", "--from", "2026-03-01", "--rate", "0.05"
    )
    assert result.exit_code != 0
    assert "no storage rate for this kind from that day" in result.stderr
    assert "billing rate set" in result.stderr


def test_the_same_block_cannot_be_added_twice(invoke: Invoke) -> None:
    """Two blocks ending at the same point would make the price ambiguous."""
    invoke("init")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "0.10", "--from", "2026-03-01")
    invoke(
        "billing",
        "rate",
        "tier",
        "--kind",
        "pick",
        "--from",
        "2026-03-01",
        "--up-to",
        "100",
        "--rate",
        "0.05",
    )
    again = invoke(
        "billing",
        "rate",
        "tier",
        "--kind",
        "pick",
        "--from",
        "2026-03-01",
        "--up-to",
        "100",
        "--rate",
        "0.04",
    )
    assert again.exit_code != 0
    assert "already has a block up to that point" in again.stderr


def test_a_block_needs_a_quantity_it_can_read(invoke: Invoke) -> None:
    invoke("init")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "0.10", "--from", "2026-03-01")
    result = invoke(
        "billing",
        "rate",
        "tier",
        "--kind",
        "pick",
        "--from",
        "2026-03-01",
        "--up-to",
        "a hundred",
        "--rate",
        "0.05",
    )
    assert result.exit_code != 0
    assert "plain decimal number" in result.stderr
