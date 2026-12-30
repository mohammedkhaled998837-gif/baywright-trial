"""`bay order note`: correcting what the next person needs to know."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_note_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(
        invoke("--json", "order", "note", "SO-1", "--note", "call before delivery").stdout
    )
    assert changed["note"] == "call before delivery"
    printed = invoke("order", "note", "SO-1")
    assert "SO-1: call before delivery" in printed.stdout


def test_a_note_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "note", "SO-1", "--note", "call before delivery")
    cleared = json.loads(invoke("--json", "order", "note", "SO-1", "--clear").stdout)
    assert cleared["note"] == ""
    result = invoke("order", "note", "SO-1", "--clear")
    assert "has no note now" in result.stdout


def test_a_shipped_order_takes_no_note(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    result = invoke("order", "note", "SO-1", "--note", "too late")
    assert result.exit_code != 0
    assert "left the building" in result.stderr


def test_a_note_that_is_too_long_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "note", "SO-1", "--note", "x" * 501)
    assert result.exit_code != 0
    assert "too long" in result.stderr
