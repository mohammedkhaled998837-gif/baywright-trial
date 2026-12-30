"""`bay order copy`: the same order again as a new draft."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def copied_customer(invoke: Invoke) -> str:
    """The customer identifier on the seeded order, which the copy has to repeat."""
    shown = json.loads(invoke("--json", "order", "show", "SO-1").stdout)
    return str(shown["order"]["customer_id"])


def test_a_copy_carries_the_customer_and_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    copied = json.loads(invoke("--json", "order", "copy", "SO-1", "--number", "SO-2").stdout)
    assert copied["number"] == "SO-2"
    assert copied["source"] == "SO-1"
    assert copied["lines"] == 1
    shown = json.loads(invoke("--json", "order", "show", "SO-2").stdout)
    assert shown["order"]["status"] == "draft"
    assert shown["order"]["customer_id"] == copied_customer(invoke)
    assert shown["lines"][0]["quantity"] == "4"


def test_a_copy_takes_a_requested_date(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "copy", "SO-1", "--number", "SO-2", "--requested", "2027-01-05")
    shown = json.loads(invoke("--json", "order", "show", "SO-2").stdout)
    assert shown["order"]["requested_at"].startswith("2027-01-05")


def test_a_copy_does_not_carry_the_original_state(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("order", "copy", "SO-1", "--number", "SO-2")
    shown = json.loads(invoke("--json", "order", "show", "SO-2").stdout)
    assert shown["order"]["status"] == "draft"


def test_a_number_already_used_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "copy", "SO-1", "--number", "SO-1")
    assert result.exit_code != 0


def test_the_copy_says_what_it_did(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "copy", "SO-1", "--number", "SO-2")
    assert result.exit_code == 0
    assert "copied 1 lines from SO-1 into SO-2" in result.stdout
