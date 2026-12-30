"""The import command: a file is validated whole before any of it is written."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke

ITEM_HEADER = (
    "sku,name,uom,handling_class,storage_requirement,weight_grams,units_per_case,"
    "shelf_life_days,status"
)
GOOD_ROW = "MILK-1,Milk 1L,each,standard,ambient,,,30,active"


def test_a_clean_file_is_imported(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "items.csv"
    source.write_text(f"{ITEM_HEADER}\n{GOOD_ROW}\n", encoding="utf-8")
    result = invoke("import", "items", "--from", str(source))
    assert result.exit_code == 0
    assert result.stdout.strip() == "imported 1 items"
    listed = json.loads(invoke("--json", "item", "list").stdout)
    assert [item["sku"] for item in listed["items"]] == ["MILK-1"]


def test_a_bad_row_is_reported_and_nothing_is_imported(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "items.csv"
    bad_row = "BAD SKU,Bread,each,standard,ambient,,,5,active"
    source.write_text(f"{ITEM_HEADER}\n{GOOD_ROW}\n{bad_row}\n", encoding="utf-8")
    result = invoke("import", "items", "--from", str(source))
    assert result.exit_code == 1
    assert "LINE" in result.stdout
    assert "3" in result.stdout
    assert "nothing imported" in result.stdout
    listed = json.loads(invoke("--json", "item", "list").stdout)
    assert listed["count"] == 0


def test_a_dry_run_writes_nothing(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "items.csv"
    source.write_text(f"{ITEM_HEADER}\n{GOOD_ROW}\n", encoding="utf-8")
    result = invoke("import", "items", "--from", str(source), "--dry-run")
    assert result.exit_code == 0
    assert result.stdout.strip() == "would import 1 items"
    listed = json.loads(invoke("--json", "item", "list").stdout)
    assert listed["count"] == 0


def test_a_header_from_another_system_is_refused(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "items.csv"
    source.write_text("sku,nome\nMILK-1,Milk\n", encoding="utf-8")
    result = invoke("import", "items", "--from", str(source))
    assert result.exit_code == 2
    assert "header does not match" in result.stderr


def test_importing_a_record_the_warehouse_already_holds_is_reported(
    invoke: Invoke, tmp_path: Path
) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "30")
    exported = tmp_path / "items.csv"
    invoke("export", "items", "--out", str(exported))
    again = invoke("import", "items", "--from", str(exported))
    assert again.exit_code == 1
    assert "already exists" in again.stdout
    assert "nothing imported" in again.stdout


def test_a_code_repeated_inside_the_file_is_reported(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "items.csv"
    source.write_text(f"{ITEM_HEADER}\n{GOOD_ROW}\n{GOOD_ROW}\n", encoding="utf-8")
    result = invoke("import", "items", "--from", str(source))
    assert result.exit_code == 1
    assert "twice in the file" in result.stdout


def test_a_role_that_does_not_exist_is_reported_not_crashed(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    source = tmp_path / "partners.csv"
    rows = "code,name,roles,email,status\nCUS-1,Cafe,courier,,active\n"
    source.write_text(rows, encoding="utf-8")
    result = invoke("import", "partners", "--from", str(source))
    assert result.exit_code == 1
    assert "not a partner role" in result.stdout
    assert "nothing imported" in result.stdout
