"""The stock and putaway commands: what is on hand, and where it goes."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def seed(invoke: Invoke, *, quantity: str = "20") -> None:
    """An item, a supplier, two locations and a posted receipt."""
    invoke("init")
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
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
        "50",
    )
    invoke(
        "location",
        "add",
        "--code",
        "B-01-01",
        "--aisle",
        "2",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "5",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-1", "--item", "BOLT-M8", "--quantity", quantity)
    invoke("receipt", "post", "DN-1")


def test_posted_stock_shows_as_not_placed(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("stock", "on-hand")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if not line.startswith("-")]
    assert lines[0].split() == ["ITEM", "LOT", "LOCATION", "QUANTITY", "OWNER"]
    assert lines[1].split() == ["BOLT-M8", "not", "placed", "20", "unassigned"]


def test_the_unplaced_filter_hides_placed_stock(invoke: Invoke) -> None:
    seed(invoke)
    invoke("putaway", "place", "--item", "BOLT-M8", "--quantity", "20")
    unplaced = invoke("--json", "stock", "on-hand", "--unplaced")
    assert json.loads(unplaced.stdout)["count"] == 0
    placed = json.loads(invoke("--json", "stock", "on-hand", "--location", "A-01-01").stdout)
    assert placed["stock"][0]["quantity"] == "20"
    assert placed["stock"][0]["placed"] is True


def test_an_empty_warehouse_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("stock", "on-hand")
    assert result.exit_code == 0
    assert "nothing on hand" in result.stdout


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("stock", "on-hand", "--item", "NOPE-1")
    assert result.exit_code == 2
    assert "no item has this sku" in result.stderr


def test_suggest_offers_only_locations_that_fit(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("putaway", "suggest", "--item", "BOLT-M8", "--quantity", "20")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if not line.startswith("-")]
    assert lines[0].split() == ["LOCATION", "COORD", "REMAINING", "HOLDS"]
    assert [line.split()[0] for line in lines[1:]] == ["A-01-01"]
    assert lines[1].split()[-1] == "empty"


def test_suggest_says_so_when_nothing_fits(invoke: Invoke) -> None:
    seed(invoke, quantity="60")
    result = invoke("putaway", "suggest", "--item", "BOLT-M8", "--quantity", "60")
    assert result.exit_code == 0
    assert "no location can take it" in result.stdout


def test_suggest_refuses_a_lot_code_the_item_does_not_have(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("putaway", "suggest", "--item", "BOLT-M8", "--quantity", "1", "--lot", "L-9")
    assert result.exit_code == 2
    assert "no lot of this item has that code" in result.stderr


def test_place_moves_the_stock_and_keeps_the_total(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("putaway", "place", "--item", "BOLT-M8", "--quantity", "20")
    assert result.exit_code == 0
    assert result.stdout.strip() == "put away 20 BOLT-M8 at A-01-01"
    placed = json.loads(invoke("--json", "stock", "on-hand", "--item", "BOLT-M8").stdout)
    assert placed["count"] == 1
    assert placed["stock"][0]["quantity"] == "20"
    assert placed["stock"][0]["placed"] is True


def test_place_refuses_more_than_the_dock_holds(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("putaway", "place", "--item", "BOLT-M8", "--quantity", "25")
    assert result.exit_code == 1
    assert "not enough unplaced stock" in result.stderr


def test_place_refuses_a_named_location_that_is_too_small(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke(
        "putaway", "place", "--item", "BOLT-M8", "--quantity", "20", "--location", "B-01-01"
    )
    assert result.exit_code == 1
    assert "cannot take this quantity" in result.stderr


def test_place_puts_the_same_item_back_in_the_same_location(invoke: Invoke) -> None:
    seed(invoke)
    invoke("putaway", "place", "--item", "BOLT-M8", "--quantity", "10")
    second = invoke("putaway", "place", "--item", "BOLT-M8", "--quantity", "10")
    assert second.stdout.strip() == "put away 10 BOLT-M8 at A-01-01"
    held = json.loads(invoke("--json", "stock", "on-hand", "--location", "A-01-01").stdout)
    assert held["stock"][0]["quantity"] == "20"


def test_the_item_ledger_carries_the_stock_after_every_move(invoke: Invoke) -> None:
    """One item, its whole history, and the figure a count would find at each step."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    ledger = json.loads(invoke("--json", "stock", "ledger", "--item", "MILK-1").stdout)
    assert ledger["sku"] == "MILK-1"
    kinds = [move["kind"] for move in ledger["moves"]]
    assert "receipt" in kinds
    assert "shipment" in kinds
    balances = [move["balance_after"] for move in ledger["moves"]]
    assert balances[0] == "10"
    assert ledger["on_hand"] == balances[-1]
    on_hand = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    total = sum(float(row["quantity"]) for row in on_hand["stock"])
    assert float(ledger["on_hand"]) == total


def test_the_item_ledger_can_be_narrowed_to_a_window(invoke: Invoke) -> None:
    """A window hides lines; it does not restart the balance from zero."""
    seed_open_order(invoke)
    everything = json.loads(invoke("--json", "stock", "ledger", "--item", "MILK-1").stdout)
    empty = json.loads(
        invoke(
            "--json",
            "stock",
            "ledger",
            "--item",
            "MILK-1",
            "--from",
            "2020-01-01",
            "--to",
            "2020-01-08",
        ).stdout
    )
    assert everything["count"] >= 1
    assert empty["count"] == 0
    assert (
        "MILK-1 has not moved"
        in invoke(
            "stock", "ledger", "--item", "MILK-1", "--from", "2020-01-01", "--to", "2020-01-08"
        ).stdout
    )


def test_an_item_ledger_for_an_unknown_sku_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("stock", "ledger", "--item", "NOPE-1")
    assert result.exit_code == 1
    assert "no item has that sku" in result.stderr
