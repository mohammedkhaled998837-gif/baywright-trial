"""`bay location mixing` and `bay location max-lots`: what a place may hold."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_mixing_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(invoke("--json", "location", "mixing", "A-01-01", "--mixed-items").stdout)
    assert changed["mixed_items"] is True
    shown = json.loads(invoke("--json", "location", "show", "A-01-01").stdout)
    assert shown["allow_mixed_items"] is True
    printed = invoke("location", "mixing", "A-01-01")
    assert "mixing allowed" in printed.stdout


def test_single_item_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("location", "mixing", "A-01-01", "--mixed-items")
    changed = json.loads(invoke("--json", "location", "mixing", "A-01-01", "--single-item").stdout)
    assert changed["mixed_items"] is False


def test_max_lots_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(invoke("--json", "location", "max-lots", "A-01-01", "--lots", "4").stdout)
    assert changed["max_lots"] == 4
    shown = json.loads(invoke("--json", "location", "show", "A-01-01").stdout)
    assert shown["max_lots"] == 4
    printed = invoke("location", "max-lots", "A-01-01")
    assert "takes 4 lots" in printed.stdout


def test_no_lots_at_all_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("location", "max-lots", "A-01-01", "--lots", "0")
    assert result.exit_code != 0
    assert "at least one lot" in result.stderr
