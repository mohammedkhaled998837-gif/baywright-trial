"""The export and import commands: a file out, the same file back in."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import Invoke

ITEM_HEADER = (
    "sku,name,uom,handling_class,storage_requirement,weight_grams,units_per_case,"
    "shelf_life_days,status"
)
GOOD_ROW = "MILK-1,Milk 1L,each,standard,ambient,,,30,active"


def test_items_export_to_stdout(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "30")
    result = invoke("export", "items")
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert lines[0] == ITEM_HEADER
    assert lines[1].startswith("MILK-1,Milk 1L,")


def test_items_export_to_a_file(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    target = tmp_path / "items.csv"
    result = invoke("export", "items", "--out", str(target))
    assert result.exit_code == 0
    assert result.stdout.strip() == f"exported 1 items to {target}"
    assert target.read_text(encoding="utf-8").splitlines()[0] == ITEM_HEADER
