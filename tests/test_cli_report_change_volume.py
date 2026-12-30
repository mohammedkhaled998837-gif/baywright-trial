"""`bay report change-volume`: which kinds of record the writing goes into."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_seeded_world_has_its_own_mix(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "change-volume").stdout)
    kinds = {entry["entity"] for entry in payload["entities"]}
    assert {"item", "partner", "receipt"} <= kinds
    assert payload["changes"] == payload["rows"]
    assert payload["busiest"] in kinds
    printed = invoke("report", "change-volume")
    assert "kinds of record" in printed.stdout


def test_two_changes_on_one_record_count_as_one_record(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "rename", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "report", "change-volume").stdout)
    items = next(entry for entry in payload["entities"] if entry["entity"] == "item")
    assert items["changes"] == 2
    assert items["records"] == 1
    assert items["per_record"] == 2.0


def test_the_limit_narrows_the_rows_read(invoke: Invoke) -> None:
    seed_open_order(invoke)
    full = json.loads(invoke("--json", "report", "change-volume").stdout)
    narrow = json.loads(invoke("--json", "report", "change-volume", "--limit", "2").stdout)
    assert narrow["rows"] == 2
    assert narrow["changes"] < full["changes"]


def test_a_single_actor_on_one_record(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "change-volume").stdout)
    partners = next(entry for entry in payload["entities"] if entry["entity"] == "partner")
    assert partners["actors"] == 1
    assert partners["records"] == 2
