"""`bay receipt note`: correcting what happened at the door."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_note_is_recorded_on_a_draft(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    changed = json.loads(
        invoke("--json", "receipt", "note", "DN-2", "--note", "two pallets short").stdout
    )
    assert changed["note"] == "two pallets short"
    printed = invoke("receipt", "note", "DN-2")
    assert "DN-2: two pallets short" in printed.stdout


def test_a_note_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "note", "DN-2", "--note", "two pallets short")
    cleared = json.loads(invoke("--json", "receipt", "note", "DN-2", "--clear").stdout)
    assert cleared["note"] == ""
    result = invoke("receipt", "note", "DN-2", "--clear")
    assert "has no note now" in result.stdout


def test_a_posted_receipt_takes_no_note(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "note", "DN-1", "--note", "too late")
    assert result.exit_code != 0
    assert "already changed the ledger" in result.stderr


def test_a_note_that_is_too_long_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke("receipt", "note", "DN-2", "--note", "x" * 501)
    assert result.exit_code != 0
    assert "too long" in result.stderr
