"""The backup commands: a copy, a check, and a restore that asks for --yes."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke


def test_a_backup_writes_a_copy_and_its_manifest(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    result = invoke("--json", "backup", "--out", str(tmp_path))
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    target = Path(payload["path"])
    assert target.exists()
    assert Path(str(target) + ".json").exists()
    assert payload["manifest"]["counts"]["item"] == 1


def test_verify_says_a_copy_is_intact(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "backup", "--out", str(tmp_path)).stdout)
    result = invoke("backup-verify", payload["path"])
    assert result.exit_code == 0
    assert "is intact" in result.stdout


def test_verify_refuses_a_copy_that_changed(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    payload = json.loads(invoke("--json", "backup", "--out", str(tmp_path)).stdout)
    target = Path(payload["path"])
    target.write_bytes(target.read_bytes() + b"x")
    result = invoke("backup-verify", str(target))
    assert result.exit_code == 1
    assert "PROBLEM" in result.stdout


def test_restore_without_yes_only_reports_what_it_would_do(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    payload = json.loads(invoke("--json", "backup", "--out", str(tmp_path)).stdout)
    result = invoke("restore", payload["path"])
    assert result.exit_code == 0
    assert "pass --yes" in result.stdout


def test_restore_with_yes_puts_the_older_state_back(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "backup", "--out", str(tmp_path)).stdout)
    invoke("item", "add", "--sku", "BREAD-1", "--name", "Bread")
    before = json.loads(invoke("--json", "item", "list").stdout)
    assert before["count"] == 2
    result = invoke("--json", "restore", payload["path"], "--yes")
    assert result.exit_code == 0
    restored = json.loads(result.stdout)
    assert restored["restored"] is True
    assert Path(restored["replaced"]).exists()
    after = json.loads(invoke("--json", "item", "list").stdout)
    assert [item["sku"] for item in after["items"]] == ["MILK-1"]


def test_restore_refuses_a_copy_that_changed_and_leaves_the_warehouse(
    invoke: Invoke, tmp_path: Path
) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "backup", "--out", str(tmp_path)).stdout)
    target = Path(payload["path"])
    target.write_bytes(target.read_bytes() + b"x")
    result = invoke("restore", str(target), "--yes")
    assert result.exit_code == 1
    assert "PROBLEM" in result.stdout
    after = json.loads(invoke("--json", "item", "list").stdout)
    assert after["count"] == 1
