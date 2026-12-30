"""`bay order requested`: correcting the day a customer asked for."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_requested_date_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(
        invoke("--json", "order", "requested", "SO-1", "--on", "2027-02-01").stdout
    )
    assert changed["requested_on"] == "2027-02-01"
    printed = invoke("order", "requested", "SO-1")
    assert "is wanted on 2027-02-01" in printed.stdout


def test_a_requested_date_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "requested", "SO-1", "--on", "2027-02-01")
    cleared = json.loads(invoke("--json", "order", "requested", "SO-1", "--clear").stdout)
    assert cleared["requested_on"] == ""
    result = invoke("order", "requested", "SO-1", "--clear")
    assert "has no requested date now" in result.stdout


def test_a_shipped_order_cannot_be_moved(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    result = invoke("order", "requested", "SO-1", "--on", "2027-02-01")
    assert result.exit_code != 0
    assert "already met the date" in result.stderr


def test_giving_both_flags_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "requested", "SO-1", "--on", "2027-02-01", "--clear")
    assert result.exit_code != 0
