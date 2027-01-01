"""What a caller sees when the same report is requested in different formats."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from baywright.cli.context import AppContext
from baywright.cli.render.report import emit_report
from baywright.config import Config


def test_csv_wins_over_json_even_with_no_rows(
    config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    code = emit_report(
        AppContext(config, json_output=True),
        headers=("SKU", "NAME"),
        rows=[],
        target="-",
        label="items",
        document=lambda: pytest.fail("CSV should not read the JSON totals"),
        empty="no items",
    )
    assert code == 0
    assert capsys.readouterr().out == "SKU,NAME\n"


def test_file_receipt_names_the_rows_and_destination(
    config: Config, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "items.csv"
    emit_report(
        AppContext(config),
        headers=("SKU", "NAME"),
        rows=[["A", "Milk, 1L"]],
        target=str(path),
        label="items",
        document={},
        empty="no items",
    )
    assert path.read_text(encoding="utf-8").splitlines() == ["SKU,NAME", 'A,"Milk, 1L"']
    assert capsys.readouterr().out == f"wrote 1 rows of items to {path}\n"


def test_empty_json_preserves_the_reports_own_totals(
    config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    emit_report(
        AppContext(config, json_output=True),
        headers=("SKU",),
        rows=[],
        target=None,
        label="items",
        document={"checked": 8, "missing": []},
        empty="no gaps",
    )
    assert json.loads(capsys.readouterr().out) == {"checked": 8, "missing": []}


def test_empty_text_never_looks_up_a_first_row(
    config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    rows: list[list[str]] = []
    emit_report(
        AppContext(config),
        headers=("SKU",),
        rows=rows,
        target=None,
        label="items",
        document={},
        empty="no gaps",
        closing=lambda: rows[0][0],
    )
    assert capsys.readouterr().out == "no gaps\n"


def test_notes_and_total_follow_the_table_in_order(
    config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    emit_report(
        AppContext(config),
        headers=("SKU",),
        rows=[["A"]],
        target=None,
        label="items",
        document={},
        empty="no gaps",
        closing=("A needs a weight", "1 gap"),
    )
    assert capsys.readouterr().out == "SKU\n---\nA\nA needs a weight\n1 gap\n"
