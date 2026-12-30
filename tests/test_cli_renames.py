"""Correcting a record's name, and resizing a location, without inventing a new code."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_an_item_can_be_renamed_and_keeps_its_sku(invoke: Invoke) -> None:
    seed_open_order(invoke)
    renamed = invoke("item", "rename", "MILK-1", "--name", "Milk 1L (chilled)")
    assert renamed.exit_code == 0
    assert "Milk 1L (chilled)" in renamed.stdout
    payload = json.loads(invoke("--json", "item", "show", "MILK-1").stdout)
    assert payload["name"] == "Milk 1L (chilled)"
    assert payload["sku"] == "MILK-1"


def test_an_item_cannot_be_renamed_to_nothing(invoke: Invoke) -> None:
    seed_open_order(invoke)
    blank = invoke("item", "rename", "MILK-1", "--name", "   ")
    assert blank.exit_code in (1, 2)
    assert "name" in blank.stderr


def test_a_partner_can_be_renamed_and_keeps_its_code(invoke: Invoke) -> None:
    seed_open_order(invoke)
    renamed = invoke("partner", "rename", "CUS-1", "--name", "Cafe Nile Two")
    assert renamed.exit_code == 0
    assert "Cafe Nile Two" in renamed.stdout
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["name"] == "Cafe Nile Two"
    assert payload["code"] == "CUS-1"


def test_a_location_can_be_resized(invoke: Invoke) -> None:
    seed_open_order(invoke)
    resized = invoke("location", "resize", "A-01-01", "--capacity", "250")
    assert resized.exit_code == 0
    assert "250" in resized.stdout
    payload = json.loads(invoke("--json", "location", "show", "A-01-01").stdout)
    assert payload["capacity"] == "250"


def test_a_location_cannot_be_made_smaller_than_what_it_holds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    refused = invoke("location", "resize", "A-01-01", "--capacity", "5")
    assert refused.exit_code == 1
    assert "already holds more" in refused.stderr
