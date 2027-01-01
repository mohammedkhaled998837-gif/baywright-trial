"""Stock leaves a place from a named lot, or from the only lot that is there."""

from __future__ import annotations

from tests.conftest import Invoke, seed_open_order

MOVE = ("stock", "move", "--item", "MILK-1", "--quantity", "2", "--from", "A-01-01")


def _second_lot(invoke: Invoke) -> None:
    """A second lot, put on its own place and then moved in beside the first."""
    place = ("location", "add", "--code", "B-02-02", "--aisle", "2", "--bay", "2", "--level", "2")
    invoke(*place, "--capacity", "100")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--customer", "CUS-1")
    line = ("receipt", "add-line", "DN-2", "--item", "MILK-1", "--quantity", "6")
    invoke(*line, "--lot", "L-2", "--expires", "2027-02-15")
    invoke("receipt", "post", "DN-2")
    placed = ("putaway", "place", "--item", "MILK-1", "--quantity", "6", "--lot", "L-2")
    assert invoke(*placed, "--location", "B-02-02").exit_code == 0
    moved = ("stock", "move", "--item", "MILK-1", "--quantity", "6", "--from", "B-02-02")
    assert "cannot take" in invoke(*moved, "--to", "A-01-01", "--lot", "L-2").stderr
    assert invoke("location", "max-lots", "A-01-01", "--lots", "2").exit_code == 0
    assert invoke(*moved, "--to", "A-01-01", "--lot", "L-2").exit_code == 0


def _held(invoke: Invoke) -> list[list[str]]:
    """What the stock page shows for the item: lot, place and quantity, row by row."""
    page = invoke("stock", "on-hand", "--item", "MILK-1").stdout.splitlines()[1:]
    return sorted(line.split()[1:4] for line in page if line.startswith("MILK-1"))


def test_the_only_lot_moves_without_being_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    assert invoke(*MOVE, "--to", "STAGE-1").exit_code == 0
    assert _held(invoke) == [["L-1", "A-01-01", "8"], ["L-1", "STAGE-1", "2"]]


def test_two_lots_have_to_be_told_apart(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_lot(invoke)
    before = _held(invoke)
    refused = invoke(*MOVE, "--to", "STAGE-1")
    assert refused.exit_code == 1
    assert "more than one lot" in refused.stderr
    assert _held(invoke) == before
    assert invoke(*MOVE, "--to", "STAGE-1", "--lot", "L-2").exit_code == 0
    assert ["L-2", "STAGE-1", "2"] in _held(invoke)
