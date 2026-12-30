"""One rule for taking stock out of a place, on every path that takes it."""

from __future__ import annotations

from tests.conftest import Invoke, seed_open_order


def _refusals(invoke: Invoke) -> dict[str, str]:
    """What each path says when asked for more than the place holds."""
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "B-02-02",
        "--aisle",
        "2",
        "--bay",
        "2",
        "--level",
        "2",
        "--capacity",
        "100",
    )
    transfer = invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "99",
        "--from",
        "A-01-01",
        "--to",
        "B-02-02",
        "--note",
        "tidying",
    )
    write_off = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "99",
        "--location",
        "A-01-01",
        "--reason",
        "crate dropped",
    )
    return {"transfer": transfer.stderr, "write-off": write_off.stderr}


def test_both_paths_refuse_the_same_sentence(invoke: Invoke) -> None:
    said = _refusals(invoke)
    assert "does not hold this much" in said["transfer"]
    assert "does not hold this much" in said["write-off"]


def test_a_quantity_the_place_holds_still_moves(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "B-02-02",
        "--aisle",
        "2",
        "--bay",
        "2",
        "--level",
        "2",
        "--capacity",
        "100",
    )
    moved = invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--from",
        "A-01-01",
        "--to",
        "B-02-02",
        "--note",
        "tidying",
    )
    assert moved.exit_code == 0
