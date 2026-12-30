"""Writing a report file refuses to replace one that is already there."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_report_file_is_not_replaced_without_force(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "rows.csv"
    target.write_text("mine\n", encoding="utf-8")
    refused = invoke("report", "place-age", "--csv", str(target))
    assert refused.exit_code != 0
    assert "already there" in refused.stderr
    assert "--force" in refused.stderr
    assert target.read_text(encoding="utf-8") == "mine\n"


def test_the_same_report_with_force_replaces_the_file(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "rows.csv"
    target.write_text("mine\n", encoding="utf-8")
    written = invoke("--force", "report", "place-age", "--csv", str(target))
    assert written.exit_code == 0, written.stderr
    assert target.read_text(encoding="utf-8").startswith("PLACE,")


def test_an_export_is_not_replaced_without_force(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "items.csv"
    target.write_text("mine\n", encoding="utf-8")
    refused = invoke("export", "items", "--out", str(target))
    assert refused.exit_code != 0
    assert "already there" in refused.stderr
    assert target.read_text(encoding="utf-8") == "mine\n"
    written = invoke("--force", "export", "items", "--out", str(target))
    assert written.exit_code == 0, written.stderr
    assert target.read_text(encoding="utf-8") != "mine\n"
